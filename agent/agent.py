import os
import warnings
from dotenv import load_dotenv

# Suppress deprecation warnings
warnings.filterwarnings("ignore", category=DeprecationWarning)
warnings.filterwarnings("ignore", category=UserWarning, module="pydantic")

from langgraph.prebuilt import create_react_agent
from langchain_core.messages import HumanMessage

from agent.tools import get_system_state, predict_chiller_power, submit_control_decision
from agent.prompt import CHILLER_CONTROL_SYSTEM_PROMPT

load_dotenv()


def get_llm():
    """Get LLM based on MODEL_PROVIDER environment variable."""
    provider = os.getenv("MODEL_PROVIDER", "holistic_ai").lower()

    if provider == "holistic_ai":
        from holistic_ai_bedrock import get_chat_model
        return get_chat_model("claude-3-5-sonnet")

    elif provider == "openai_compatible":
        from langchain_openai import ChatOpenAI
        return ChatOpenAI(
            model=os.getenv("OPENAI_COMPATIBLE_MODEL_NAME", "llama-3.3-70b"),
            base_url=os.getenv("OPENAI_COMPATIBLE_BASE_URL"),
            api_key=os.getenv("OPENAI_COMPATIBLE_API_KEY"),
            temperature=0
        )

    else:
        raise ValueError(f"Unknown MODEL_PROVIDER: {provider}. Use 'holistic_ai' or 'openai_compatible'")


def build_agent():
    llm = get_llm()
    tools = [get_system_state, predict_chiller_power, submit_control_decision]

    agent = create_react_agent(
        llm.with_config({"system": CHILLER_CONTROL_SYSTEM_PROMPT}),
        tools=tools
    )

    return agent


if __name__ == "__main__":
    import sys
    import json

    query = sys.argv[1] if len(sys.argv) > 1 else "What chiller configuration should we use at 2025-07-15 14:00:00?"

    agent = build_agent()
    result = agent.invoke({"messages": [HumanMessage(content=query)]})

    print(f"\nQuery: {query}\n")
    print("=" * 80)
    print("AGENT EXECUTION TRACE")
    print("=" * 80)

    # Print detailed information about each message/tool call
    for i, msg in enumerate(result['messages']):
        msg_type = type(msg).__name__

        if msg_type == "HumanMessage":
            print(f"\n[{i}] USER INPUT")
            print(f"    {msg.content}")

        elif msg_type == "AIMessage":
            if hasattr(msg, 'tool_calls') and msg.tool_calls:
                print(f"\n[{i}] TOOL CALLS")
                for tool_call in msg.tool_calls:
                    print(f"    Tool: {tool_call['name']}")
                    print(f"    Input: {json.dumps(tool_call['args'], indent=6)}")
            elif msg.content:
                print(f"\n[{i}] AI RESPONSE")
                print(f"    {msg.content}")

        elif msg_type == "ToolMessage":
            print(f"\n[{i}] TOOL OUTPUT")
            print(f"    Tool: {msg.name}")
            try:
                output = json.loads(msg.content) if isinstance(msg.content, str) else msg.content
                print(f"    Result: {json.dumps(output, indent=6)}")
            except:
                print(f"    Result: {msg.content}")

    print("\n" + "=" * 80)
    print("FINAL RESPONSE")
    print("=" * 80)
    print(result['messages'][-1].content if result['messages'][-1].content else "(No text output - decision submitted via tool)")
    print("=" * 80)

    # Show trace URL if LangSmith is enabled
    if os.getenv("LANGCHAIN_TRACING_V2") == "true":
        print("\n✓ LangSmith tracing enabled")
        print("  View traces at: https://smith.langchain.com")
