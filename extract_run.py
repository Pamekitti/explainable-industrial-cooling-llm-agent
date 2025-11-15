"""
Extract complete data from an agent run.
Enhanced for chiller control agent with decision extraction.
"""

import os
import json
from collections import Counter
from langsmith import Client
from dotenv import load_dotenv

load_dotenv()


def extract_run_data(run_id: str):
    """Extract raw run data - no formatting."""
    client = Client()

    # Get the run
    run = client.read_run(run_id)

    # Dump everything as raw JSON
    print(json.dumps(run.dict(), indent=2, default=str))

    # Get all child runs recursively
    print("\n\n" + "="*100)
    print("CHILD RUNS")
    print("="*100)

    def get_children(parent_id, depth=0):
        children = list(client.list_runs(trace_id=run.trace_id, select=["id", "name", "run_type", "inputs", "outputs", "error", "start_time", "end_time", "parent_run_id"]))
        for child in children:
            if child.parent_run_id == parent_id:
                print(json.dumps(child.dict(), indent=2, default=str))
                get_children(child.id, depth + 1)

    get_children(run.id)


def print_raw_trace_tree(run, depth=0):
    """Print complete trace tree with ALL data (no truncation)."""
    indent = "  " * depth
    print(f"\n{indent}{'='*80}")
    print(f"{indent}Run: {run.name} ({run.run_type})")
    print(f"{indent}ID: {run.id}")
    print(f"{indent}{'='*80}")

    # Full inputs
    if run.inputs:
        print(f"{indent}INPUTS (Complete):")
        print(json.dumps(run.inputs, indent=2))

    # Full outputs
    if run.outputs:
        print(f"\n{indent}OUTPUTS (Complete):")
        print(json.dumps(run.outputs, indent=2))

    # Error if any
    if run.error:
        print(f"\n{indent}❌ ERROR:")
        print(f"{indent}{run.error}")

    # Timing
    if run.latency:
        print(f"\n{indent}Latency: {run.latency:.2f}s")

    # Recursively print child runs
    if run.child_runs:
        print(f"\n{indent}Child Runs ({len(run.child_runs)}):")
        for child in run.child_runs:
            print_raw_trace_tree(child, depth + 1)


def print_trace_tree(run, depth=0):
    """Recursively print trace tree (summary view)."""
    indent = "  " * depth
    print(f"{indent}├─ {run.name} ({run.run_type})")

    if run.inputs:
        print(f"{indent}   Input: {str(run.inputs)[:80]}...")
    if run.outputs:
        print(f"{indent}   Output: {str(run.outputs)[:80]}...")
    if run.error:
        print(f"{indent}   ❌ Error: {run.error}")

    # Print child runs
    for child in run.child_runs:
        print_trace_tree(child, depth + 1)


def extract_control_decision(run_id: str):
    """Extract just the control decision from a run."""
    client = Client()
    run = client.read_run(run_id)

    print("="*80)
    print(f"CONTROL DECISION - Run {run_id[:8]}")
    print("="*80)

    # Extract timestamp from metadata
    metadata = run.extra.get('metadata', {}) if hasattr(run, 'extra') and run.extra else {}
    timestamp = metadata.get('timestamp', 'Unknown')

    print(f"Timestamp: {timestamp}")
    print(f"Status: {run.status}")
    if run.latency:
        print(f"Latency: {run.latency:.2f}s")

    # Find the submit_control_decision tool call
    decision_found = False

    # Check outputs for tool messages
    if run.outputs and 'messages' in run.outputs:
        for msg in run.outputs['messages']:
            if isinstance(msg, dict) and msg.get('type') == 'tool':
                if msg.get('name') == 'submit_control_decision':
                    try:
                        decision = json.loads(msg['content']) if isinstance(msg['content'], str) else msg['content']
                        print("\nRecommended Chillers:")
                        for chiller in decision.get('recommended_chillers', []):
                            print(f"  - {chiller}")
                        print(f"\nReasoning:")
                        print(f"  {decision.get('reasoning', 'N/A')}")
                        decision_found = True
                        break
                    except:
                        pass

    if not decision_found:
        print("\n⚠️  No control decision found in this run")

    print("="*80)


def extract_run_decisions(run_id: str, project_name: str = None):
    """Extract all decisions from a run (could be 1 or 96 if it's a full-day simulation)."""
    if not project_name:
        project_name = os.getenv("LANGSMITH_PROJECT", "cooling-control-agent")

    client = Client()

    print("="*80)
    print(f"EXTRACTING DECISIONS FOR RUN")
    print("="*80)
    print(f"Run ID: {run_id}")
    print("="*80)

    # Use the tag to find all runs with this run_id
    tag = f"run_{run_id}"

    try:
        runs = list(client.list_runs(
            project_name=project_name,
            filter=f'has(tags, "{tag}")'
        ))

        print(f"Found {len(runs)} agent executions\n")

        decisions = []
        for run in runs:
            metadata = run.extra.get('metadata', {}) if hasattr(run, 'extra') and run.extra else {}
            timestamp = metadata.get('timestamp', 'Unknown')
            run_number = metadata.get('run_number', 0)

            # Find decision in outputs
            if run.outputs and 'messages' in run.outputs:
                for msg in run.outputs['messages']:
                    if isinstance(msg, dict) and msg.get('type') == 'tool':
                        if msg.get('name') == 'submit_control_decision':
                            try:
                                decision = json.loads(msg['content']) if isinstance(msg['content'], str) else msg['content']
                                decisions.append({
                                    'run_number': run_number,
                                    'timestamp': timestamp,
                                    'chillers': decision.get('recommended_chillers', []),
                                    'reasoning': decision.get('reasoning', '')
                                })
                                break
                            except:
                                pass

        # Sort by run_number
        decisions.sort(key=lambda x: x.get('run_number', 0))

        if decisions:
            print("\nDECISION SUMMARY")
            print("="*80)

            # Count configurations
            config_counts = Counter()
            for d in decisions:
                config = ", ".join(sorted(d['chillers']))
                config_counts[config] += 1

            total = len(decisions)
            for config, count in config_counts.most_common():
                pct = (count / total) * 100
                print(f"{config:30s}: {count:3d} runs ({pct:5.1f}%)")

            # Save to JSON
            os.makedirs("results", exist_ok=True)
            output_file = f"results/run_{run_id[:8]}_decisions.json"
            with open(output_file, 'w') as f:
                json.dump({
                    "run_id": run_id,
                    "total_decisions": len(decisions),
                    "decisions": decisions
                }, f, indent=2)

            print(f"\n✓ Saved {len(decisions)} decisions to {output_file}")
        else:
            print("⚠️  No decisions found")

    except Exception as e:
        print(f"❌ Error: {e}")


def extract_decisions_by_tag(tag: str, project_name: str = None):
    """Extract all control decisions for runs with a specific tag."""
    if not project_name:
        project_name = os.getenv("LANGSMITH_PROJECT", "cooling-control-agent")

    client = Client()

    print("="*80)
    print(f"EXTRACTING DECISIONS - Tag: {tag}")
    print("="*80)

    decisions = []

    try:
        # Filter runs by tag
        runs = list(client.list_runs(
            project_name=project_name,
            filter=f'has(tags, "{tag}")'
        ))

        print(f"Found {len(runs)} runs with tag '{tag}'\n")

        for run in runs:
            metadata = run.extra.get('metadata', {}) if hasattr(run, 'extra') and run.extra else {}
            timestamp = metadata.get('timestamp', 'Unknown')

            # Find decision in outputs
            if run.outputs and 'messages' in run.outputs:
                for msg in run.outputs['messages']:
                    if isinstance(msg, dict) and msg.get('type') == 'tool':
                        if msg.get('name') == 'submit_control_decision':
                            try:
                                decision = json.loads(msg['content']) if isinstance(msg['content'], str) else msg['content']
                                decisions.append({
                                    'timestamp': timestamp,
                                    'run_id': str(run.id),
                                    'chillers': decision.get('recommended_chillers', []),
                                    'reasoning': decision.get('reasoning', '')
                                })
                                break
                            except:
                                pass

        # Print summary
        if decisions:
            print("\nDECISION SUMMARY")
            print("="*80)

            # Count configurations
            config_counts = Counter()
            for d in decisions:
                config = ", ".join(sorted(d['chillers']))
                config_counts[config] += 1

            total = len(decisions)
            for config, count in config_counts.most_common():
                pct = (count / total) * 100
                print(f"{config:30s}: {count:3d} runs ({pct:5.1f}%)")

            # Save to JSON
            os.makedirs("results", exist_ok=True)
            output_file = f"results/decisions_{tag}.json"
            with open(output_file, 'w') as f:
                json.dump(decisions, f, indent=2)

            print(f"\n✓ Saved {len(decisions)} decisions to {output_file}")
        else:
            print("⚠️  No decisions found")

    except Exception as e:
        print(f"❌ Error: {e}")


def list_recent_runs(project_name: str, limit: int = 5):
    """List recent runs from a project."""
    client = Client()

    print(f"\nRecent runs in '{project_name}':")
    print("="*70)

    try:
        for run in client.list_runs(project_name=project_name, limit=limit):
            status_icon = "✅" if run.status == "success" else "❌"
            print(f"{status_icon} {run.id}")
            print(f"   {run.name} - {run.latency:.2f}s" if run.latency else f"   {run.name}")

            # Show tags if any
            if hasattr(run, 'extra') and run.extra and 'tags' in run.extra:
                tags = run.extra.get('tags', [])
                if tags:
                    print(f"   Tags: {', '.join(tags)}")

            if run.error:
                print(f"   Error: {run.error}")
            print()
    except Exception as e:
        print(f"❌ Error accessing LangSmith: {e}")
        print("\nPossible issues:")
        print("  1. Project doesn't exist yet")
        print("  2. API key doesn't have permission")
        print("  3. API key is invalid")
        print("\nTo fix:")
        print("  1. Go to https://smith.langchain.com")
        print("  2. Create a project called 'chiller-control-agent'")
        print("  3. Or update LANGCHAIN_PROJECT in .env to an existing project")
        print("  4. Verify your LANGCHAIN_API_KEY is correct")
        print("\nAfter running your agent, come back here to extract runs.")


if __name__ == "__main__":
    import sys

    project = os.getenv("LANGSMITH_PROJECT", "cooling-control-agent")

    if len(sys.argv) > 1:
        command = sys.argv[1]

        if command == "--tag" or command == "-t":
            # Extract all decisions by tag
            if len(sys.argv) > 2:
                tag = sys.argv[2]
                extract_decisions_by_tag(tag, project)
            else:
                print("Usage: python extract_run.py --tag <tag-name>")
                print("\nCommon tags:")
                print("  full_day_simulation")
                print("  day_2025-03-20")
                print("  hour_14")

        elif command == "--raw" or command == "-r":
            # Extract raw run data
            if len(sys.argv) > 2:
                run_id = sys.argv[2]
                extract_run_data(run_id)
            else:
                print("Usage: python extract_run.py --raw <run-id>")

        else:
            # Default: treat as run_id and extract all decisions for that run
            run_id = command
            extract_run_decisions(run_id, project)

    else:
        # List recent runs
        list_recent_runs(project)
        print("\nUsage:")
        print("  python extract_run.py                    # List recent runs")
        print("  python extract_run.py <run-id>           # Extract all decisions from run (1 or 96)")
        print("  python extract_run.py -t <tag>           # Extract all decisions with tag")
        print("  python extract_run.py -r <run-id>        # Extract raw run data")
        print("\nExamples:")
        print("  python extract_run.py abc123-def456...   # Get all decisions from full-day run")
        print("  python extract_run.py -t day_2025-03-20  # Get all decisions from specific day")
