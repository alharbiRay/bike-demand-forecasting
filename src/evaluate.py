"""Regression metrics: RMSE, MAE and R²."""

import numpy as np
from sklearn.metrics import mean_absolute_error, mean_squared_error, r2_score


def rmse(y_true, y_pred) -> float:
    """Root mean squared error, in "bikes per hour". Big mistakes count extra."""
    return float(np.sqrt(mean_squared_error(y_true, y_pred)))


def regression_metrics(y_true, y_pred) -> dict:
    """The three metrics we report everywhere.

    - RMSE: typical error, punishes large misses more.
    - MAE: average absolute miss, easy to explain ("off by ~N bikes").
    - R²: share of the variation the model explains (1.0 = perfect, 0 = guessing the mean).
    """
    return {
        "rmse": rmse(y_true, y_pred),
        "mae": float(mean_absolute_error(y_true, y_pred)),
        "r2": float(r2_score(y_true, y_pred)),
    }


def evaluate(fitted_model, X, y, **labels) -> dict:
    """Predict with a fitted model and return metrics plus descriptive labels.

    `labels` (e.g. split="chronological", model="Regression tree") become
    columns in the final results table.
    """
    return {**labels, **regression_metrics(y, fitted_model.predict(X))}
