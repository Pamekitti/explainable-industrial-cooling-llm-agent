# -*- coding: utf-8 -*-
import sys
from pathlib import Path

sys.path.append(str(Path(__file__).parent.parent))

from langchain_core.tools import tool
from utils.environment_interface import ChillerEnvironment


env = ChillerEnvironment()


@tool
def get_system_state(timestamp: str) -> dict:
    """
    Get the current chiller system state at a given timestamp.

    Args:
        timestamp: ISO format timestamp (e.g., "2025-07-15 14:00:00")

    Returns:
        Complete system state including cooling load, weather, chiller states, and power consumption
    """
    return env.get_current_state(timestamp)


@tool
def predict_chiller_power(chiller_id: str, evap_temp: float, cond_temp: float, cooling_rate: float) -> dict:
    """
    Predict power consumption for a single chiller given operating conditions.

    Args:
        chiller_id: Chiller identifier ("chiller_1", "chiller_2", or "chiller_3")
        evap_temp: Evaporator leaving water temperature in Fahrenheit
        cond_temp: Condenser entering water temperature in Fahrenheit
        cooling_rate: Cooling load in tons

    Returns:
        Dictionary with predicted power in kW and model statistics
    """
    predicted_power = env.predict_power(chiller_id, evap_temp, cond_temp, cooling_rate)

    model_data = env.models.get(chiller_id, {})

    return {
        "chiller_id": chiller_id,
        "predicted_power_kw": round(predicted_power, 1),
        "model_r2": round(model_data.get('r2', 0), 4),
        "model_rmse_kw": round(model_data.get('rmse', 0), 1)
    }
