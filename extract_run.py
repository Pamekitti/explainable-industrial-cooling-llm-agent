"""
Extract complete data from an agent run.
"""

import os
import json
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
            if run.error:
                print(f"   Error: {run.error}")
            print()
    except Exception as e:
        print(f"❌ Error accessing LangSmith: {e}")
        print("\nPossible issues:")
        print("  1. Project 'cooling-control-agent' doesn't exist yet")
        print("  2. API key doesn't have permission")
        print("  3. API key is invalid")
        print("\nTo fix:")
        print("  1. Go to https://smith.langchain.com")
        print("  2. Create a project called 'cooling-control-agent'")
        print("  3. Or update LANGSMITH_PROJECT in .env to an existing project")
        print("  4. Verify your LANGSMITH_API_KEY is correct")
        print("\nAfter running your agent, come back here to extract runs.")


if __name__ == "__main__":
    import sys

    if len(sys.argv) > 1:
        # Extract specific run
        run_id = sys.argv[1]
        extract_run_data(run_id)
    else:
        # List recent runs
        project = os.getenv("LANGSMITH_PROJECT", "cooling-control-agent")
        list_recent_runs(project)
        print("\nTo extract a specific run:")
        print(f"  python extract_run.py <run-id>")
