import os
import json
import uuid
import warnings
from datetime import datetime, timedelta
from dotenv import load_dotenv

warnings.filterwarnings("ignore", category=DeprecationWarning)
warnings.filterwarnings("ignore", category=UserWarning, module="pydantic")

from langchain_core.messages import HumanMessage
from langchain_core.runnables import RunnableConfig

from agent.agent import build_agent

load_dotenv()


def run_full_day_simulation(start_date: str, num_runs: int = 96, output_file: str = None):
    """
    Run the chiller control agent for multiple timestamps.
    All runs share the same run_id.

    Args:
        start_date: Starting date in format "2025-07-15"
        num_runs: Number of 15-minute intervals to run (default: 96 for full day)
        output_file: JSON file to save all decisions
    """
    # Create results directory if it doesn't exist
    os.makedirs("results", exist_ok=True)

    if output_file is None:
        output_file = f"results/decisions_{start_date}_n{num_runs}.json"
    elif not output_file.startswith("results/"):
        output_file = f"results/{output_file}"

    print("=" * 80)
    print("CHILLER CONTROL AGENT - SIMULATION")
    print("=" * 80)
    print(f"Start date: {start_date}")
    print(f"Number of runs: {num_runs} (15-minute intervals)")
    
    # Generate ONE run_id for all 96 runs
    run_id = str(uuid.uuid4())
    print(f"Run ID: {run_id}")
    print(f"\nTo extract all decisions later:")
    print(f"  python extract_run.py {run_id}")
    print("=" * 80)

    # Build agent once
    agent = build_agent()

    # Parse start date and time
    base_time = datetime.strptime(f"{start_date} 00:00:00", "%Y-%m-%d %H:%M:%S")

    # Collect all decisions
    all_decisions = []

    # Run for specified number of timestamps
    for i in range(num_runs):
        current_time = base_time + timedelta(minutes=i*15)
        timestamp = current_time.strftime("%Y-%m-%d %H:%M:%S")

        # Create query
        query = f"What chiller configuration should we use at {timestamp}?"

        # Create config - all runs share the same run_id
        config = RunnableConfig(
            run_name=f"chiller_{timestamp[11:16].replace(':', '')}",
            tags=[
                f"run_{run_id}",  # All runs tagged with same run_id
                f"day_{timestamp[:10]}",
                f"hour_{timestamp[11:13]}",
                "simulation"
            ],
            metadata={
                "run_id": run_id,  # Same for all runs
                "timestamp": timestamp,
                "run_number": i + 1,
                "total_runs": num_runs,
                "date": start_date
            }
        )

        # Run agent
        print(f"[{i+1}/{num_runs}] {timestamp}...", end=" ", flush=True)

        try:
            result = agent.invoke(
                {"messages": [HumanMessage(content=query)]},
                config=config
            )

            # Extract decision from tool messages
            decision = None
            for msg in result['messages']:
                if hasattr(msg, 'name') and msg.name == 'submit_control_decision':
                    try:
                        decision = json.loads(msg.content) if isinstance(msg.content, str) else msg.content
                    except:
                        decision = msg.content
                    break

            if decision:
                decision_record = {
                    "run_id": run_id,
                    "timestamp": timestamp,
                    "run_number": i + 1,
                    "recommended_chillers": decision.get("recommended_chillers", []),
                    "reasoning": decision.get("reasoning", "")
                }
                all_decisions.append(decision_record)

                chillers_str = ", ".join(decision.get("recommended_chillers", []))
                print(f"✓ {chillers_str}")
            else:
                print("✗ No decision")

        except Exception as e:
            print(f"✗ {str(e)[:50]}")
            all_decisions.append({
                "run_id": run_id,
                "timestamp": timestamp,
                "run_number": i + 1,
                "error": str(e)
            })

    # Save all decisions to JSON
    with open(output_file, 'w') as f:
        json.dump({
            "run_id": run_id,
            "simulation_date": start_date,
            "total_runs": num_runs,
            "successful_runs": len([d for d in all_decisions if "error" not in d]),
            "decisions": all_decisions
        }, f, indent=2)

    print("\n" + "=" * 80)
    print("SIMULATION COMPLETE")
    print("=" * 80)
    print(f"Run ID: {run_id}")
    print(f"Total runs: {num_runs}")
    print(f"Successful: {len([d for d in all_decisions if 'error' not in d])}")
    print(f"Errors: {len([d for d in all_decisions if 'error' in d])}")
    print(f"\nResults saved to: {output_file}")

    # Print summary statistics
    print("\n" + "=" * 80)
    print("DECISION SUMMARY")
    print("=" * 80)

    config_counts = {}
    for decision in all_decisions:
        if "error" not in decision:
            config = ", ".join(sorted(decision.get("recommended_chillers", [])))
            config_counts[config] = config_counts.get(config, 0) + 1

    successful = len([d for d in all_decisions if "error" not in d])
    for config, count in sorted(config_counts.items(), key=lambda x: x[1], reverse=True):
        percentage = (count / successful) * 100 if successful > 0 else 0
        print(f"{config:30s}: {count:3d} runs ({percentage:5.1f}%)")

    # Show extraction command
    if os.getenv("LANGSMITH_TRACING") == "true":
        print("\n" + "=" * 80)
        print("✓ LangSmith tracing enabled")
        print(f"  Extract all decisions: python extract_run.py {run_id}")
        print("=" * 80)


if __name__ == "__main__":
    import sys

    # Parse arguments
    start_date = sys.argv[1] if len(sys.argv) > 1 else "2025-07-15"
    num_runs = 96  # Default
    output_file = None

    # Check for num_runs argument
    if len(sys.argv) > 2:
        try:
            # Try to parse as number
            num_runs = int(sys.argv[2])
            # If there's a 3rd arg, it's the output file
            if len(sys.argv) > 3:
                output_file = sys.argv[3]
        except ValueError:
            # If it's not a number, it's the output file
            output_file = sys.argv[2]

    print(f"\nUsage: python main.py <date> [num_runs] [output_file]")
    print(f"  date:        {start_date}")
    print(f"  num_runs:    {num_runs}")
    print(f"  output_file: {output_file or 'auto-generated'}\n")

    run_full_day_simulation(start_date, num_runs, output_file)
