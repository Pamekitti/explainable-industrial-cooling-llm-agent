# -*- coding: utf-8 -*-
"""
Environment Interface for Chiller System
Provides tools for AI agent to interact with chiller plant data
"""

import pandas as pd
import numpy as np
import joblib
from pathlib import Path


class ChillerEnvironment:
    """Interface to chiller system historical data"""

    def __init__(self, data_path: str = "data/jwm_chiller_jan_to_oct_fixed.csv", models_dir: str = "models"):
        self.data_path = Path(data_path)
        self.models_dir = Path(models_dir)
        self.df = None
        self.models = {}
        self._load_data()
        self._load_models()

    def _load_data(self):
        self.df = pd.read_csv(self.data_path, index_col=0, header=[0, 1])
        self.df.index = pd.to_datetime(self.df.index)
        print(f"Loaded {len(self.df)} records from {self.df.index.min()} to {self.df.index.max()}")

    def _load_models(self):
        for model_file in self.models_dir.glob("*.pkl"):
            config_name = model_file.stem
            self.models[config_name] = joblib.load(model_file)
            print(f"Loaded model: {config_name}")

    def get_current_state(self, timestamp: str) -> dict:
        """
        Get system state at a specific timestamp

        Args:
            timestamp: ISO format timestamp string (e.g., "2025-07-15 14:00:00")

        Returns:
            dict: Complete system state including chillers, weather, and plant
        """
        # Convert timestamp to pandas datetime with timezone
        ts = pd.to_datetime(timestamp)
        # Match the timezone of the data
        if ts.tz is None and self.df.index.tz is not None:
            ts = ts.tz_localize(self.df.index.tz)

        # Find closest timestamp in data (within 15 min tolerance)
        idx = self.df.index.get_indexer([ts], method='nearest')[0]
        actual_ts = self.df.index[idx]

        # Check if timestamp is within tolerance (15 min)
        time_diff = abs((actual_ts - ts).total_seconds() / 60)
        if time_diff > 15:
            raise ValueError(f"No data found within 15 min of {timestamp}. Closest is {actual_ts} ({time_diff:.1f} min away)")

        # Get the row
        row = self.df.iloc[idx]

        # Extract chiller states
        chiller_states = {}
        for chiller_num in [1, 2, 3]:
            chiller_name = f"chiller_{chiller_num}"
            power = row[(chiller_name, 'power')]
            rla = row[(chiller_name, 'percentage_rla')]

            chiller_states[chiller_name] = {
                "enabled": bool(power > 10),  # Consider enabled if power > 10 kW
                "power": float(power) if pd.notna(power) else 0.0,
                "percentage_rla": float(rla) if pd.notna(rla) else 0.0,
                "evap_leaving_temp": float(row[(chiller_name, 'evap_leaving_water_temperature')]) if pd.notna(row[(chiller_name, 'evap_leaving_water_temperature')]) else None,
                "cond_entering_temp": float(row[(chiller_name, 'cond_entering_water_temperature')]) if pd.notna(row[(chiller_name, 'cond_entering_water_temperature')]) else None,
            }

        # Build state dictionary
        state = {
            "timestamp": str(actual_ts),
            "cooling_load": float(row[('plant', 'cooling_rate')]),
            "outdoor_wetbulb": float(row[('outdoor_weather_station', 'wetbulb_temperature')]),
            "outdoor_drybulb": float(row[('outdoor_weather_station', 'drybulb_temperature')]),
            "humidity": float(row[('outdoor_weather_station', 'humidity')]),
            "chilled_water_supply_temp": float(row[('chilled_water_loop', 'supply_water_temperature')]),
            "chiller_states": chiller_states,
            "total_power": float(row[('plant', 'power')]),
        }

        return state

    def predict_power(self, chiller_id: str, evap_temp: float, cond_temp: float, cooling_rate: float) -> float:
        if chiller_id not in self.models:
            raise ValueError(f"No model loaded for {chiller_id}")

        model_data = self.models[chiller_id]
        model = model_data['model']
        poly = model_data['poly']

        X = np.array([[evap_temp, cond_temp, cooling_rate]])
        X_poly = poly.transform(X)
        predicted_power = model.predict(X_poly)[0]

        return float(predicted_power)


def predict_power(chiller_id: str, evap_temp: float, cond_temp: float, cooling_rate: float, models_dir: str = "models") -> float:
    env = ChillerEnvironment(models_dir=models_dir)
    return env.predict_power(chiller_id, evap_temp, cond_temp, cooling_rate)


# Convenience function for quick access
def get_current_state(timestamp: str, data_path: str = "data/jwm_chiller_jan_to_oct_fixed.csv") -> dict:
    """
    Quick access function to get system state

    Args:
        timestamp: ISO format timestamp string
        data_path: Path to chiller data CSV

    Returns:
        dict: System state
    """
    env = ChillerEnvironment(data_path)
    return env.get_current_state(timestamp)


if __name__ == "__main__":
    env = ChillerEnvironment()

    test_ts = "2025-01-31 21:00:00"
    state = env.get_current_state(test_ts)

    ch1 = state['chiller_states']['chiller_1']
    predicted = env.predict_power('chiller_1', ch1['evap_leaving_temp'], ch1['cond_entering_temp'], state['cooling_load'])

    print(f"Predicted: {predicted:.1f} kW")
    print(f"Actual: {state['total_power']:.1f} kW")
    print(f"Error: {abs(predicted - state['total_power']):.1f} kW")
