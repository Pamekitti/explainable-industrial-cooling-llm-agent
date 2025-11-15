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
from tools import get_system_state, predict_chiller_power
from prompt import CHILLER_CONTROL_SYSTEM_PROMPT

load_dotenv()


# Structured Output Schema
class ControlDecision(BaseModel):
    """AI control decision for chiller plant."""
    recommended_chillers: List[str] = Field(description="Which chillers to enable, e.g. ['chiller_1'] or ['chiller_1', 'chiller_3']")
    predicted_power_kw: float = Field(description="Expected plant power in kW")
    reasoning: str = Field(description="Brief explanation why this is optimal (2-3 sentences max)")


def build_agent(use_structured_output=False):
    llm = get_chat_model("claude-3-5-sonnet")

    tools = [get_system_state, predict_chiller_power]

    if use_structured_output:
        agent = create_react_agent(
            llm.with_config({"system": CHILLER_CONTROL_SYSTEM_PROMPT}),
            tools=tools,
            response_format=ControlDecision
        )
    else:
        agent = create_react_agent(
            llm.with_config({"system": CHILLER_CONTROL_SYSTEM_PROMPT}),
            tools=tools
        )

    return agent


if __name__ == "__main__":
    import sys

    query = sys.argv[1] if len(sys.argv) > 1 else "What chiller configuration should we use at 2025-07-15 14:00:00?"
    use_structured = "--structured" in sys.argv

    agent = build_agent(use_structured_output=use_structured)
    result = agent.invoke({"messages": [HumanMessage(content=query)]})

    print(f"\nQuery: {query}\n")

    if use_structured and "structured_response" in result:
        # Show structured control decision
        d = result["structured_response"]
        print("=" * 50)
        print("CONTROL DECISION")
        print("=" * 50)
        print(f"Enable: {', '.join(d.recommended_chillers)}")
        print(f"Predicted Power: {d.predicted_power_kw:.1f} kW")
        print(f"\nReasoning: {d.reasoning}")
        print("=" * 50)
    else:
        # Show regular response
        print(f"Response: {result['messages'][-1].content}")

    # Show trace URL if LangSmith is enabled
    if os.getenv("LANGCHAIN_TRACING_V2") == "true":
        print("\n✓ LangSmith tracing enabled")
        print("  View traces at: https://smith.langchain.com")
