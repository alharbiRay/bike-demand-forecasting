"""Model builders and small tuning helpers.

Every model is a scikit-learn Pipeline (preprocessing + model), so the exact
same steps run on training, validation and test data. No hidden manual steps.
"""

import pandas as pd
from sklearn.ensemble import HistGradientBoostingRegressor
from sklearn.linear_model import LinearRegression
from sklearn.model_selection import TimeSeriesSplit
from sklearn.pipeline import Pipeline
from sklearn.tree import DecisionTreeRegressor

from src.evaluate import rmse
from src.features import RANDOM_STATE, make_onehot_preprocessor, make_passthrough_preprocessor


def make_linear_regression(onehot: bool = True) -> Pipeline:
    """Linear regression, with or without one-hot encoding of categories."""
    prep = make_onehot_preprocessor() if onehot else make_passthrough_preprocessor()
    return Pipeline([("prep", prep), ("model", LinearRegression())])


def make_regression_tree(max_depth=None, max_leaf_nodes=None) -> Pipeline:
    """A single decision tree. Its size is controlled by depth or number of leaves."""
    tree = DecisionTreeRegressor(
        max_depth=max_depth,
        max_leaf_nodes=max_leaf_nodes,
        random_state=RANDOM_STATE,  # ties between splits are broken the same way every run
    )
    return Pipeline([("prep", make_passthrough_preprocessor()), ("model", tree)])


def make_gradient_boosting(learning_rate: float = 0.1, max_leaf_nodes: int = 31) -> Pipeline:
    """BONUS model: many small trees, each one fixing the errors of the previous ones."""
    model = HistGradientBoostingRegressor(
        learning_rate=learning_rate,
        max_leaf_nodes=max_leaf_nodes,
        max_iter=300,
        early_stopping=False,  # early stopping would use a hidden random split; we tune on our own validation set
        random_state=RANDOM_STATE,
    )
    return Pipeline([("prep", make_passthrough_preprocessor()), ("model", model)])


def tree_size_sweep(param: str, values, X_train, y_train, X_val, y_val) -> pd.DataFrame:
    """Train one tree per value of `param` and record train / validation RMSE.

    This is how we see under- and overfitting: training error keeps going down
    as the tree grows, but validation error stops improving and goes back up.
    """
    rows = []
    for value in values:
        model = make_regression_tree(**{param: value}).fit(X_train, y_train)
        rows.append(
            {
                param: value,
                "n_leaves": model["model"].get_n_leaves(),
                "train_rmse": rmse(y_train, model.predict(X_train)),
                "val_rmse": rmse(y_val, model.predict(X_val)),
            }
        )
    return pd.DataFrame(rows)


def time_series_cv_sweep(depths, X_train, y_train, n_splits: int = 5) -> pd.DataFrame:
    """Cross-validation that respects time: each fold trains on the past
    and validates on the block that comes right after it.

    X_train must be sorted in time order for this to be correct.
    """
    cv = TimeSeriesSplit(n_splits=n_splits)
    rows = []
    for depth in depths:
        fold_scores = []
        for train_idx, val_idx in cv.split(X_train):
            model = make_regression_tree(max_depth=depth)
            model.fit(X_train.iloc[train_idx], y_train.iloc[train_idx])
            fold_scores.append(rmse(y_train.iloc[val_idx], model.predict(X_train.iloc[val_idx])))
        rows.append(
            {
                "max_depth": depth,
                "cv_rmse_mean": pd.Series(fold_scores).mean(),
                "cv_rmse_std": pd.Series(fold_scores).std(),
            }
        )
    return pd.DataFrame(rows)


def boosting_grid(X_train, y_train, X_val, y_val) -> pd.DataFrame:
    """Small grid search for the bonus model, scored on validation data only."""
    rows = []
    for learning_rate in [0.05, 0.1]:
        for max_leaf_nodes in [15, 31, 63]:
            model = make_gradient_boosting(learning_rate, max_leaf_nodes).fit(X_train, y_train)
            rows.append(
                {
                    "learning_rate": learning_rate,
                    "max_leaf_nodes": max_leaf_nodes,
                    "val_rmse": rmse(y_val, model.predict(X_val)),
                }
            )
    return pd.DataFrame(rows).sort_values("val_rmse").reset_index(drop=True)
