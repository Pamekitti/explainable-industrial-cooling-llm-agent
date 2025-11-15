# -*- coding: utf-8 -*-
import pandas as pd
import numpy as np
from sklearn.preprocessing import PolynomialFeatures
from sklearn.linear_model import LinearRegression
from sklearn.metrics import mean_squared_error, r2_score
import joblib
from pathlib import Path

DATA_PATH = "data/jwm_chiller_jan_to_oct_fixed.csv"
MODELS_DIR = Path("models")
MODELS_DIR.mkdir(exist_ok=True)


def load_data():
    df = pd.read_csv(DATA_PATH, index_col=0, header=[0, 1])
    df.index = pd.to_datetime(df.index)
    return df


def train_chiller_model(df, chiller_num):
    chiller_name = f"chiller_{chiller_num}"
    other_chillers = [f"chiller_{i}" for i in [1, 2, 3] if i != chiller_num]

    mask = (df[(chiller_name, 'power')] > 100)
    for other in other_chillers:
        mask &= (df[(other, 'power')] < 10)

    data = df[mask].copy()
    print(f"\n{chiller_name}: {len(data)} samples where only this chiller is running")

    if len(data) < 100:
        print(f"WARNING: Only {len(data)} samples for {chiller_name}")
        return None

    X = data[[
        (chiller_name, 'evap_leaving_water_temperature'),
        (chiller_name, 'cond_entering_water_temperature'),
        ('plant', 'cooling_rate')
    ]].values

    y = data[('plant', 'power')].values

    valid_idx = ~np.isnan(X).any(axis=1) & ~np.isnan(y)
    X = X[valid_idx]
    y = y[valid_idx]

    print(f"Training samples after removing NaN: {len(X)}")

    poly = PolynomialFeatures(degree=2, include_bias=False)
    X_poly = poly.fit_transform(X)

    model = LinearRegression()
    model.fit(X_poly, y)

    y_pred = model.predict(X_poly)
    rmse = np.sqrt(mean_squared_error(y, y_pred))
    r2 = r2_score(y, y_pred)

    print(f"  RMSE: {rmse:.2f} kW")
    print(f"  R²:   {r2:.4f}")

    model_data = {
        'model': model,
        'poly': poly,
        'chiller_num': chiller_num,
        'rmse': rmse,
        'r2': r2,
        'n_samples': len(X)
    }

    return model_data


def main():
    print("Loading data...")
    df = load_data()

    print("\nTraining models for all chillers...")
    for chiller_num in [1, 2, 3]:
        model_data = train_chiller_model(df, chiller_num)

        if model_data is not None:
            model_path = MODELS_DIR / f"chiller_{chiller_num}.pkl"
            joblib.dump(model_data, model_path)
            print(f"  Saved to {model_path}")

    print("\nDone!")


if __name__ == "__main__":
    main()
