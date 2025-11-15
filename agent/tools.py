# -*- coding: utf-8 -*-
import sys
from pathlib import Path

sys.path.append(str(Path(__file__).parent.parent))

from langchain_core.tools import tool
from utils.environment_interface import ChillerEnvironment


env = ChillerEnvironment()


@tool
def submit_control_decision(recommended_chillers: list, reasoning: str) -> dict:
    """
    Submit your final control decision for which chillers to enable.

    Call this tool when you have determined the optimal chiller configuration.
    This is your FINAL answer - call this tool to complete the task.

    Args:
        recommended_chillers: List of chiller names to enable, e.g., ["chiller_1"] or ["chiller_1", "chiller_3"]
        reasoning: Brief explanation (2-3 sentences) why this configuration is optimal

    Returns:
        The formatted control decision as JSON
    """
    import json

    decision = {
        "recommended_chillers": recommended_chillers,
        "reasoning": reasoning
    }

    # Print the JSON output
    print("\n" + "=" * 60)
    print("CONTROL DECISION")
    print("=" * 60)
    print(json.dumps(decision, indent=2))
    print("=" * 60)

    return decision


@tool
def get_system_state(timestamp: str) -> dict:
    """
    Get complete chiller plant state at a specific time from historical data.

    Use this to observe current cooling load, outdoor weather, which chillers are running,
    their temperatures, power consumption, and overall plant efficiency.

    Args:
        timestamp: ISO format timestamp like "2025-07-15 14:00:00"

    Returns:
        Dict with: cooling_load (tons), outdoor_wetbulb (F), outdoor_drybulb (F),
        chiller_states (enabled, power, temps for each chiller), total_power (kW)
    """
    return env.get_current_state(timestamp)


@tool
def predict_chiller_power(chiller_id: str, evap_temp: float, cond_temp: float, cooling_rate: float) -> dict:
    """
    Predict plant power consumption if running ONLY this single chiller at given conditions.

    Uses polynomial regression models trained on historical data where only one chiller was running.
    The prediction is for total PLANT power (chiller + auxiliaries), not just chiller power.

    Use this to compare different single-chiller scenarios or estimate power for a configuration.

    Args:
        chiller_id: Which chiller ("chiller_1", "chiller_2", or "chiller_3")
        evap_temp: Evaporator leaving water temp (F), typically 44-48F
        cond_temp: Condenser entering water temp (F), depends on outdoor wetbulb + 7-10F
        cooling_rate: Total cooling load (tons)

    Returns:
        predicted_power_kw: Expected plant power (kW)
        model_r2: Model accuracy (0-1, higher is better)
        model_rmse_kw: Typical prediction error (kW)
    """
    predicted_power = env.predict_power(chiller_id, evap_temp, cond_temp, cooling_rate)

    model_data = env.models.get(chiller_id, {})

    return {
        "chiller_id": chiller_id,
        "predicted_power_kw": round(predicted_power, 1),
        "model_r2": round(model_data.get('r2', 0), 4),
        "model_rmse_kw": round(model_data.get('rmse', 0), 1)
    }
