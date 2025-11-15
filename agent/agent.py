"""
Cooling Control ReAct Agent using Holistic AI / Bedrock Proxy API.

- Uses hackathon Bedrock Proxy endpoint instead of OpenAI.
- Wraps the HTTP API in a LangChain-compatible ChatModel so LangGraph can use it.
- Keeps the same perception -> plan -> simulate -> evaluate -> execute tool pipeline.

Requires:
    pip install "langgraph" "langchain-core" "requests" "python-dotenv"

Env (.env in project root):
    HOLISTIC_API_ENDPOINT
    HOLISTIC_TEAM_ID
    HOLISTIC_API_TOKEN
    HOLISTIC_MODEL_ID
    HOLISTIC_MAX_TOKENS (optional, default 1024)
"""

from __future__ import annotations

import os
import json
from typing import Any, Dict, List, Optional, Union, Sequence
from copy import deepcopy

import requests
from dotenv import load_dotenv

from langgraph.prebuilt import create_react_agent
from langchain_core.tools import tool, BaseTool
from langchain_core.language_models.chat_models import BaseChatModel
from langchain_core.messages import BaseMessage, AIMessage, HumanMessage, SystemMessage
from langchain_core.outputs import ChatResult, ChatGeneration

from prompts import SYSTEM_PROMPT


# ---------------------------------------------------------
# Environment & config
# ---------------------------------------------------------

load_dotenv()

HOLISTIC_API_ENDPOINT = os.getenv("HOLISTIC_API_ENDPOINT")
HOLISTIC_TEAM_ID = os.getenv("HOLISTIC_TEAM_ID")
HOLISTIC_API_TOKEN = os.getenv("HOLISTIC_API_TOKEN")
HOLISTIC_MODEL_ID = os.getenv("HOLISTIC_MODEL_ID", "us.anthropic.claude-3-5-sonnet-20241022-v2:0")
HOLISTIC_MAX_TOKENS = int(os.getenv("HOLISTIC_MAX_TOKENS", "1024"))

for key, value in [
    ("HOLISTIC_API_ENDPOINT", HOLISTIC_API_ENDPOINT),
    ("HOLISTIC_TEAM_ID", HOLISTIC_TEAM_ID),
    ("HOLISTIC_API_TOKEN", HOLISTIC_API_TOKEN),
]:
    if not value:
        raise ValueError(f"Missing required env var: {key}")


# ---------------------------------------------------------
# Custom ChatModel wrapper for Holistic / Bedrock Proxy
# ---------------------------------------------------------

class HolisticChatModel(BaseChatModel):
    """
    Minimal ChatModel that calls the hackathon Bedrock Proxy API.

    It implements LangChain's BaseChatModel so LangGraph's create_react_agent
    can treat it like any other chat model.
    """

    api_endpoint: str = HOLISTIC_API_ENDPOINT
    team_id: str = HOLISTIC_TEAM_ID
    api_token: str = HOLISTIC_API_TOKEN
    model: str = HOLISTIC_MODEL_ID
    max_tokens: int = HOLISTIC_MAX_TOKENS

    # Optional knobs (you can wire them into the payload later if needed)
    temperature: float = 0.2
    bound_tools: Optional[List[Dict[str, Any]]] = None

    @property
    def _llm_type(self) -> str:
        return "holistic_bedrock_proxy"

    def _convert_tools_to_api_format(self, tools: Sequence[Union[BaseTool, Dict[str, Any]]]) -> List[Dict[str, Any]]:
        """
        Convert LangChain tools to Bedrock/Claude API format.
        
        Format:
        {
            "name": "tool_name",
            "description": "description",
            "input_schema": {
                "type": "object",
                "properties": {...},
                "required": [...]
            }
        }
        """
        api_tools = []
        for tool_obj in tools:
            if isinstance(tool_obj, dict):
                # Already in API format
                api_tools.append(tool_obj)
            elif isinstance(tool_obj, BaseTool):
                # Convert LangChain tool to API format
                tool_schema = {}
                if hasattr(tool_obj, 'args_schema') and tool_obj.args_schema is not None:
                    # Try model_json_schema first (Pydantic v2)
                    if hasattr(tool_obj.args_schema, 'model_json_schema'):
                        try:
                            tool_schema = tool_obj.args_schema.model_json_schema()
                        except (AttributeError, TypeError):
                            pass
                    # Fallback to deprecated schema() method (Pydantic v1)
                    if not tool_schema and hasattr(tool_obj.args_schema, 'schema'):
                        try:
                            tool_schema = tool_obj.args_schema.schema()
                        except (AttributeError, TypeError):
                            pass
                
                api_tool = {
                    "name": tool_obj.name,
                    "description": tool_obj.description or "",
                    "input_schema": {
                        "type": "object",
                        "properties": tool_schema.get("properties", {}),
                        "required": tool_schema.get("required", []),
                    }
                }
                api_tools.append(api_tool)
        return api_tools

    def bind_tools(
        self,
        tools: Sequence[Union[BaseTool, Dict[str, Any]]],
        **kwargs: Any,
    ) -> "HolisticChatModel":
        """
        Bind tools to this model instance.
        
        Returns a new instance with tools bound.
        """
        # Create a new instance with tools bound
        # Use model_copy() if available (Pydantic v2), otherwise use deepcopy
        try:
            bound_model = self.model_copy(deep=True)
        except AttributeError:
            # Fallback for older Pydantic versions
            bound_model = deepcopy(self)
        
        bound_model.bound_tools = self._convert_tools_to_api_format(tools)
        return bound_model

    def _convert_messages(self, messages: List[BaseMessage]) -> List[Dict[str, str]]:
        """
        Convert LangChain messages to Bedrock Proxy format.

        Note: Some Bedrock APIs don't support system messages, so we merge
        system messages into the first user message if present.

        {
            "role": "user" | "assistant",
            "content": "text..."
        }
        """
        converted: List[Dict[str, str]] = []
        system_content_parts = []
        
        for m in messages:
            role = m.type
            if role == "human":
                role = "user"
            elif role == "ai":
                role = "assistant"
            elif role == "system":
                # Collect system messages to prepend to first user message
                content = m.content
                if isinstance(content, list):
                    content = " ".join(
                        getattr(part, "text", str(part)) for part in content
                    )
                system_content_parts.append(str(content))
                continue  # Skip adding system message directly
            else:
                # Fallback; should not really happen in this graph
                role = "user"

            content = m.content
            # Handle potential list content (rare but possible)
            if isinstance(content, list):
                # Just stringify for now; you can refine if you use rich content
                content = " ".join(
                    getattr(part, "text", str(part)) for part in content
                )

            # If this is the first user message and we have system content, prepend it
            if role == "user" and system_content_parts and len(converted) == 0:
                system_prefix = "\n\n".join(system_content_parts) + "\n\n"
                content = system_prefix + str(content)
            
            converted.append(
                {
                    "role": role,
                    "content": str(content),
                }
            )
        return converted

    def _generate(
        self,
        messages: List[BaseMessage],
        stop: Optional[List[str]] = None,
        **kwargs: Any,
    ) -> ChatResult:
        """
        Core method called by LangChain. It must return a ChatResult.
        """
        payload: Dict[str, Any] = {
            "team_id": self.team_id,
            "api_token": self.api_token,  # Required in request body (API expects this)
            "model": self.model,
            "messages": self._convert_messages(messages),
            "max_tokens": kwargs.get("max_tokens", self.max_tokens),
        }

        # Add tools if bound
        if self.bound_tools:
            payload["tools"] = self.bound_tools

        # You can add temperature here if the proxy supports it.
        # e.g., payload["temperature"] = self.temperature

        headers = {
            "Content-Type": "application/json",
            # Keep headers for backward compatibility, but body is primary
            "X-Team-ID": self.team_id,
            "X-API-Token": self.api_token,
        }

        response = requests.post(
            self.api_endpoint,
            headers=headers,
            json=payload,
            timeout=60,
        )
        
        # Better error handling to see what the API is complaining about
        if not response.ok:
            try:
                error_data = response.json()
                error_msg = f"API Error {response.status_code}: {error_data}"
            except:
                error_msg = f"API Error {response.status_code}: {response.text}"
            raise RuntimeError(
                f"Holistic API request failed.\n"
                f"Status: {response.status_code}\n"
                f"Error: {error_msg}\n"
                f"Request payload: {json.dumps(payload, indent=2)}"
            )
        
        response.raise_for_status()

        data = response.json()
        # According to the guide: result["content"][0]["text"] is the main text. :contentReference[oaicite:1]{index=1}
        try:
            text = data["content"][0]["text"]
        except Exception as e:
            raise RuntimeError(
                f"Unexpected response format from Holistic API: {data}"
            ) from e

        ai_message = AIMessage(content=text)
        generation = ChatGeneration(message=ai_message)

        return ChatResult(
            generations=[generation],  # List of ChatGeneration, not nested list
            llm_output={"metadata": data.get("metadata")},
        )


# ---------------------------------------------------------
# Tool stubs (same pipeline as before)
# ---------------------------------------------------------

@tool
def perceive_system_state(context: Dict[str, Any]) -> Dict[str, Any]:
    """
    Read and normalize the current cooling system state.

    Args:
        context: Arbitrary state from upstream systems, e.g.:
            {
                "building_id": "...",
                "raw_sensors": {...},
                "weather": {...},
                "operational_constraints": {...}
            }

    Returns:
        A normalized, high-level state summary. For now this is a stub that just echoes
        the input plus a 'status' field. Replace this later with real aggregation / normalization.
    """
    return {
        "status": "stub_perception",
        "normalized_state": context,
    }


@tool
def plan_control_actions(normalized_state: Dict[str, Any]) -> Dict[str, Any]:
    """
    Create a candidate control plan for the cooling system.

    Args:
        normalized_state: Output from `perceive_system_state` or an equivalent structure.

    Returns:
        A candidate control plan (stub).
    """
    return {
        "status": "stub_plan",
        "candidate_actions": [
            {
                "component": "chiller_1",
                "action": "set_chilled_water_setpoint",
                "value": 7.0,
                "units": "degC",
            }
        ],
        "assumptions": [
            "Load will not spike more than 10% in the next 15 minutes.",
            "Outdoor temperature remains within +/- 2°C of current value.",
        ],
    }


@tool
def simulate_in_physics_sandbox(plan: Dict[str, Any]) -> Dict[str, Any]:
    """
    Run a 'what-if' simulation of the candidate control plan in a simplified thermodynamic model.

    Args:
        plan: The candidate control plan produced by `plan_control_actions` or similar.

    Returns:
        A mock simulation result. Replace with a real physics / digital twin integration.
    """
    candidate_actions = plan.get("candidate_actions", [])
    return {
        "status": "stub_simulation",
        "candidate_actions": candidate_actions,
        "predicted_effects": {
            "time_horizon_min": 15,
            "delta_supply_temp_degC": -0.5,
            "delta_it_room_temp_degC": -0.2,
            "delta_power_kw": -15.0,
            "risk_flags": [],
        },
    }


@tool
def evaluate_plan_with_safety(simulation_result: Dict[str, Any]) -> Dict[str, Any]:
    """
    Evaluate the simulated plan for safety, constraint violations, and efficiency.
    """
    predicted = simulation_result.get("predicted_effects", {})
    risk_flags = predicted.get("risk_flags", [])
    is_safe = len(risk_flags) == 0

    return {
        "status": "stub_evaluation",
        "is_safe": is_safe,
        "constraint_violations": risk_flags,
        "efficiency_comment": (
            "Likely reduces cooling energy slightly while maintaining safe temperatures "
            "(stub evaluation – replace with real KPIs)."
        ),
        "recommended": is_safe,
    }


@tool
def execute_plan(plan: Dict[str, Any]) -> Dict[str, Any]:
    """
    Execute the validated control plan on the live system (or send it for operator approval).

    NOTE: This is a stub. In real life you must integrate with your BMS / control API
    and obey change-management, safety interlocks, etc.
    """
    return {
        "status": "stub_execution",
        "applied_actions": plan.get("candidate_actions", []),
        "mode": "DRY_RUN",
        "operator_notification": "Plan has been staged for execution (stub).",
    }


TOOLS = [
    perceive_system_state,
    plan_control_actions,
    simulate_in_physics_sandbox,
    evaluate_plan_with_safety,
    execute_plan,
]


# ---------------------------------------------------------
# Build ReAct agent graph
# ---------------------------------------------------------

def build_cooling_control_agent():
    """
    Create the LangGraph ReAct agent using the HolisticChatModel.
    
    Follows the pattern from 02_custom_tools.ipynb.
    """
    model = HolisticChatModel()

    # Follow notebook pattern: create_react_agent(llm, tools=[...])
    agent = create_react_agent(model, tools=TOOLS)
    return agent


agent_app = build_cooling_control_agent()


# ---------------------------------------------------------
# Simple CLI runtime for manual testing
# ---------------------------------------------------------

def run_cli():
    
    import argparse

    parser = argparse.ArgumentParser(description="Cooling Control ReAct Agent (Holistic API) CLI")
    parser.add_argument(
        "--query",
        type=str,
        required=True,
        help="Natural language description of the cooling control situation.",
    )
    args = parser.parse_args()

    # Follow notebook pattern: messages with SystemMessage and HumanMessage
    messages = []
    # Include system prompt as SystemMessage if you want it
    if SYSTEM_PROMPT.strip():
        messages.append(SystemMessage(content=SYSTEM_PROMPT))
    # Add user query as HumanMessage (following notebook pattern)
    messages.append(HumanMessage(content=args.query))
    
    inputs = {"messages": messages}
    result = agent_app.invoke(inputs)
    messages = result.get("messages", [])

    if not messages:
        print("No messages returned from agent.")
        return

    final_message = messages[-1]
    content = getattr(final_message, "content", final_message)

    print("\n=== Agent Response ===")
    print(content)

    print("\n=== Raw State (debug) ===")
    print(json.dumps(result, default=str, indent=2))


if __name__ == "__main__":
    run_cli()
