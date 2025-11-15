import os
import warnings
from typing import List
from dotenv import load_dotenv
from pydantic import BaseModel, Field

# Suppress deprecation warnings
warnings.filterwarnings("ignore", category=DeprecationWarning)
warnings.filterwarnings("ignore", category=UserWarning, module="pydantic")

from langgraph.prebuilt import create_react_agent
from langchain_core.tools import tool
from langchain_core.messages import HumanMessage

from holistic_ai_bedrock import get_chat_model

load_dotenv()


# Structured Output Schema
class SystemAnalysis(BaseModel):
    """Analysis of the chiller system state."""
    timestamp: str = Field(description="Timestamp analyzed")
    status: str = Field(description="Overall system status: normal/warning/critical")
    summary: str = Field(description="One sentence summary")
    key_metrics: List[str] = Field(description="3-5 important metrics")
    recommendations: List[str] = Field(description="2-3 recommendations")


@tool
def get_system_state(timestamp: str) -> dict:
    """Get the current chiller system state at a given timestamp."""
    return {
        "timestamp": timestamp,
        "cooling_load_tons": 850,
        "outdoor_temp_f": 75,
        "chilled_water_temp_f": 44,
        "total_power_kw": 450
    }


def build_agent(use_structured_output=False):
    llm = get_chat_model("claude-3-5-sonnet")

    if use_structured_output:
        agent = create_react_agent(
            llm,
            tools=[get_system_state],
            response_format=SystemAnalysis
        )
    else:
        agent = create_react_agent(llm, tools=[get_system_state])

    return agent


if __name__ == "__main__":
    import sys

    query = sys.argv[1] if len(sys.argv) > 1 else "Analyze the system state at 2025-01-15 14:00:00"
    use_structured = "--structured" in sys.argv

    agent = build_agent(use_structured_output=use_structured)
    result = agent.invoke({"messages": [HumanMessage(content=query)]})

    print(f"\nQuery: {query}\n")

    if use_structured and "structured_response" in result:
        # Show structured output
        structured = result["structured_response"]
        print("=== STRUCTURED OUTPUT ===")
        print(f"Timestamp: {structured.timestamp}")
        print(f"Status: {structured.status}")
        print(f"Summary: {structured.summary}")
        print(f"\nKey Metrics:")
        for metric in structured.key_metrics:
            print(f"  • {metric}")
        print(f"\nRecommendations:")
        for rec in structured.recommendations:
            print(f"  • {rec}")
    else:
        # Show regular response
        print(f"Response: {result['messages'][-1].content}")

    # Show trace URL if LangSmith is enabled
    if os.getenv("LANGCHAIN_TRACING_V2") == "true":
        print("\n✓ LangSmith tracing enabled")
        print("  View traces at: https://smith.langchain.com")
