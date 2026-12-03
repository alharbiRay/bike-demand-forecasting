"""Cleaning, feature lists, splitting and preprocessing."""

import pandas as pd
from sklearn.compose import ColumnTransformer
from sklearn.model_selection import train_test_split
from sklearn.preprocessing import OneHotEncoder

RANDOM_STATE = 42
TARGET = "cnt"
DATE_COL = "dteday"

# `casual + registered == cnt`, so keeping them would let the model "cheat":
# it would read the answer instead of learning it (data leakage).
LEAKAGE_COLS = ["casual", "registered"]
# `instant` is just a row number. It carries no real information.
ID_COLS = ["instant"]

# Numbers that are really labels (e.g. season 1..4). The distance between
# codes means nothing, so linear regression should see them one-hot encoded.
CATEGORICAL_COLS = ["season", "weathersit", "weekday", "mnth", "hr"]
# Real numbers or simple 0/1 flags. They can be used as they are.
NUMERIC_COLS = ["yr", "holiday", "workingday", "temp", "atemp", "hum", "windspeed"]
FEATURES = CATEGORICAL_COLS + NUMERIC_COLS

# Chronological (block) split: learn from the past, check on the future.
TRAIN_END = "2012-06-30"
VAL_END = "2012-09-30"


def clean_data(df: pd.DataFrame) -> pd.DataFrame:
    """Drop leakage / ID columns and sort rows in time order."""
    df = df.drop(columns=LEAKAGE_COLS + ID_COLS)
    df = df.drop_duplicates()
    # Sorting by day and hour makes "earlier" and "later" well defined.
    return df.sort_values([DATE_COL, "hr"]).reset_index(drop=True)


def split_X_y(df: pd.DataFrame) -> tuple[pd.DataFrame, pd.Series]:
    """Separate inputs (X) from the target (y). `dteday` is NOT a feature."""
    return df[FEATURES], df[TARGET]


def chronological_split(df: pd.DataFrame):
    """Train = 2011-01-01..2012-06-30, validation = Jul-Sep 2012, test = Oct-Dec 2012."""
    train = df[df[DATE_COL] <= TRAIN_END]
    val = df[(df[DATE_COL] > TRAIN_END) & (df[DATE_COL] <= VAL_END)]
    test = df[df[DATE_COL] > VAL_END]
    return train, val, test


def random_split(df: pd.DataFrame, n_val: int, n_test: int):
    """Shuffled split with the SAME sizes as the chronological one.

    Same sizes make the comparison fair: only the way rows are chosen changes.
    """
    train_val, test = train_test_split(df, test_size=n_test, random_state=RANDOM_STATE, shuffle=True)
    train, val = train_test_split(train_val, test_size=n_val, random_state=RANDOM_STATE, shuffle=True)
    return train, val, test


def make_onehot_preprocessor() -> ColumnTransformer:
    """One-hot encode the categorical columns and pass numeric ones through.

    Linear regression needs this: with one-hot, every hour (or month...) gets
    its own weight, instead of forcing a straight line through hour 0..23.
    `handle_unknown="ignore"` avoids crashes if a category is missing in training.
    """
    return ColumnTransformer(
        [
            ("onehot", OneHotEncoder(handle_unknown="ignore"), CATEGORICAL_COLS),
            ("numeric", "passthrough", NUMERIC_COLS),
        ],
        verbose_feature_names_out=False,  # keep short names like "hr_8"
    )


def make_passthrough_preprocessor() -> ColumnTransformer:
    """Keep all columns as they are.

    Trees split on thresholds ("hr <= 6.5"), so integer codes work fine
    and keep the tree small and easy to read.
    """
    return ColumnTransformer([("all", "passthrough", FEATURES)], verbose_feature_names_out=False)
