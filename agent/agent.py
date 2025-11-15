import os
import warnings
from dotenv import load_dotenv

# Suppress deprecation warnings
warnings.filterwarnings("ignore", category=DeprecationWarning)
warnings.filterwarnings("ignore", category=UserWarning, module="pydantic")

from langgraph.prebuilt import create_react_agent
from langchain_core.messages import HumanMessage

from holistic_ai_bedrock import get_chat_model
from tools import get_system_state, predict_chiller_power
from prompt import CHILLER_CONTROL_SYSTEM_PROMPT

load_dotenv()


def build_agent():
    llm = get_chat_model("claude-3-5-sonnet")
    tools = [get_system_state, predict_chiller_power]

    agent = create_react_agent(
        llm.with_config({"system": CHILLER_CONTROL_SYSTEM_PROMPT}),
        tools=tools
    )

    return agent


if __name__ == "__main__":
    import sys

    query = sys.argv[1] if len(sys.argv) > 1 else "What chiller configuration should we use at 2025-07-15 14:00:00?"

    agent = build_agent()
    result = agent.invoke({"messages": [HumanMessage(content=query)]})

    print(f"\nQuery: {query}\n")
    print("=" * 60)
    print(result['messages'][-1].content)
    print("=" * 60)

    # Show trace URL if LangSmith is enabled
    if os.getenv("LANGCHAIN_TRACING_V2") == "true":
        print("\n✓ LangSmith tracing enabled")
        print("  View traces at: https://smith.langchain.com")
