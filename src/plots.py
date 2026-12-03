"""All figures, drawn in two themes.

- light: white background, used in the report and README.
- dark:  slate background matching the slides.

Each `plot_*` function draws ONE figure using the colors it receives.
`save_both` calls it twice (light + dark) and saves both PNGs at 200 dpi,
so the two versions can never drift apart.
"""

from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from matplotlib import font_manager

from src.data import PROJECT_ROOT

FIG_DIR = PROJECT_ROOT / "figures"
FONT_DIR = PROJECT_ROOT / "assets" / "fonts"

# Season codes follow the calendar: code 1 starts on 1 Jan, code 2 on 21 Mar, ...
# (The UCI readme calls code 1 "spring", but the dates show it is winter.)
SEASON_NAMES = {1: "Winter", 2: "Spring", 3: "Summer", 4: "Fall"}

THEMES = {
    "light": {
        "bg": "#FFFFFF",
        "text": "#2B3440",
        "muted": "#5F6B7A",
        "grid": "#E6E9EE",
        "font_size": 11,
        "primary": "#2F7FB0",  # blue
        "positive": "#3A9A72",  # green
        "neutral": "#8A94A3",  # gray
    },
    "dark": {
        "bg": "#2B3440",
        "text": "#F2F4F7",
        "muted": "#A9B4C2",
        "grid": "#3A4552",
        "font_size": 13,  # slides are viewed from a distance, so a bit larger
        "primary": "#7CC4E4",  # sky blue
        "positive": "#8FD3B6",  # mint
        "neutral": "#A9B4C2",  # soft gray
    },
}


def _font_family() -> str:
    """Use Lato if its files are in assets/fonts, otherwise Calibri."""
    lato_files = list(Path(FONT_DIR).glob("Lato-*.ttf"))
    for path in lato_files:
        font_manager.fontManager.addfont(str(path))
    return "Lato" if lato_files else "Calibri"


def _rc(theme: dict) -> dict:
    """Matplotlib settings for one theme: calm colors, light grid, no box."""
    return {
        "font.family": _font_family(),
        "font.size": theme["font_size"],
        "figure.facecolor": theme["bg"],
        "axes.facecolor": theme["bg"],
        "savefig.facecolor": theme["bg"],
        "text.color": theme["text"],
        "axes.labelcolor": theme["text"],
        "axes.titlecolor": theme["text"],
        "axes.titlesize": theme["font_size"] + 2,
        "axes.titleweight": "normal",
        "axes.titlelocation": "left",
        "axes.edgecolor": theme["muted"],
        "axes.spines.top": False,
        "axes.spines.right": False,
        "axes.grid": True,
        "axes.grid.axis": "y",
        "grid.color": theme["grid"],
        "grid.linewidth": 0.8,
        "xtick.color": theme["muted"],
        "ytick.color": theme["muted"],
        "legend.frameon": False,
        "legend.labelcolor": theme["text"],
        "lines.linewidth": 2,
    }


def save_both(plot_fn, name: str, **data) -> None:
    """Draw `plot_fn` in both themes and save figures/<theme>/<name>.png.

    The dark copy (for slides) has slightly larger text and, for single charts,
    no title. It is closed right away; the light copy stays open so the
    notebook shows it under the cell.
    """
    for theme_name in ["dark", "light"]:
        theme = THEMES[theme_name]
        with plt.rc_context(_rc(theme)):
            fig = plot_fn(c=theme, **data)
            if theme_name == "dark" and len(fig.axes) == 1:
                # On a slide, the slide title already states the point.
                fig.axes[0].set_title("")
            fig.tight_layout()
            out = FIG_DIR / theme_name / f"{name}.png"
            out.parent.mkdir(parents=True, exist_ok=True)
            fig.savefig(out, dpi=200)
        if theme_name == "dark":
            plt.close(fig)


# ---------------------------------------------------------------- EDA


def plot_by_hour(df: pd.DataFrame, c: dict):
    """Average rentals per hour, working days vs. weekends/holidays."""
    fig, ax = plt.subplots(figsize=(8, 4.2))
    hourly = df.groupby(["workingday", "hr"])["cnt"].mean().unstack(0)
    ax.plot(hourly.index, hourly[1], color=c["primary"], label="Working day")
    ax.plot(hourly.index, hourly[0], color=c["neutral"], linestyle="--", label="Weekend / holiday")
    # Direct labels, so identity does not depend on color alone.
    ax.text(18.6, hourly.loc[17, 1] - 15, "Working day", color=c["text"])
    ax.text(10.2, hourly.loc[13, 0] + 25, "Weekend / holiday", color=c["text"])
    ax.set(xlabel="Hour of day", ylabel="Average rentals per hour", xticks=range(0, 24, 2))
    ax.set_title("Two daily patterns: commute peaks vs. a midday hill")
    ax.set_ylim(bottom=0)
    return fig


def _temperature_bins(df: pd.DataFrame) -> pd.Series:
    """Average rentals per 2 °C bin, keeping only bins with at least 30 hours.

    Bins with only a handful of hours (the very hottest days) are too noisy to trust.
    """
    temp_c = df["temp"] * 41  # dataset stores temp / 41 (normalised); convert back to °C
    groups = df.groupby(pd.cut(temp_c, bins=np.arange(-8, 44, 2)), observed=True)["cnt"]
    stats = groups.agg(["mean", "size"])
    stats = stats[stats["size"] >= 30]
    return pd.Series(stats["mean"].values, index=[interval.mid for interval in stats.index])


def plot_by_temperature(df: pd.DataFrame, c: dict):
    """Rentals vs. temperature (°C), with the average per 2 °C bin."""
    fig, ax = plt.subplots(figsize=(8, 4.2))
    ax.scatter(df["temp"] * 41, df["cnt"], s=4, alpha=0.12, color=c["neutral"], linewidths=0)
    binned = _temperature_bins(df)
    ax.plot(binned.index, binned.values, color=c["primary"], marker="o", markersize=5)
    ax.annotate(
        "Average per 2 °C",
        (binned.index[-6], binned.values[-6]),
        xytext=(-20, 60),
        textcoords="offset points",
        color=c["text"],
        arrowprops={"arrowstyle": "-", "color": c["muted"]},
    )
    ax.set(xlabel="Temperature (°C)", ylabel="Rentals per hour")
    ax.set_title("More riders as it gets warmer, levelling off above 30 °C")
    return fig


def plot_by_season(df: pd.DataFrame, c: dict):
    """Average hourly rentals per season."""
    fig, ax = plt.subplots(figsize=(8, 4.2))
    means = df.groupby("season")["cnt"].mean().rename(SEASON_NAMES)
    bars = ax.bar(means.index, means.values, color=c["primary"], width=0.6)
    ax.bar_label(bars, fmt="%.0f", padding=4, color=c["text"])
    ax.set(ylabel="Average rentals per hour")
    ax.set_title("Summer and fall are busiest, winter is quietest")
    ax.grid(False)
    return fig


def plot_eda_overview(df: pd.DataFrame, c: dict):
    """Hour, temperature and season side by side (for one slide)."""
    fig, axes = plt.subplots(1, 3, figsize=(13, 4))
    hourly = df.groupby(["workingday", "hr"])["cnt"].mean().unstack(0)
    axes[0].plot(hourly.index, hourly[1], color=c["primary"], label="Working day")
    axes[0].plot(hourly.index, hourly[0], color=c["neutral"], linestyle="--", label="Weekend")
    axes[0].legend(loc="upper left", ncols=2)
    axes[0].set_ylim(0, hourly.max().max() * 1.3)  # headroom so the legend sits above the lines
    axes[0].set(title="By hour", xlabel="Hour of day", ylabel="Avg rentals / hour", xticks=range(0, 24, 4))

    binned = _temperature_bins(df)
    axes[1].plot(binned.index, binned.values, color=c["primary"], marker="o", markersize=4)
    axes[1].set(title="By temperature", xlabel="Temperature (°C)", ylabel="Avg rentals / hour")

    means = df.groupby("season")["cnt"].mean().rename(SEASON_NAMES)
    bars = axes[2].bar(means.index, means.values, color=c["primary"], width=0.6)
    axes[2].bar_label(bars, fmt="%.0f", padding=3, color=c["text"])
    axes[2].set(title="By season", ylabel="Avg rentals / hour")
    axes[2].grid(False)
    for ax in axes[1:]:
        ax.set_ylim(bottom=0)
    return fig


def plot_daily_timeline(df: pd.DataFrame, train_end: str, val_end: str, c: dict):
    """Daily total rentals over two years, with the train / validation / test blocks shaded."""
    fig, ax = plt.subplots(figsize=(10, 4))
    daily = df.groupby("dteday")["cnt"].sum()
    ax.plot(daily.index, daily.values, color=c["primary"], linewidth=1.2)
    start, end = daily.index.min(), daily.index.max()
    blocks = [
        (start, pd.Timestamp(train_end), "Train", 0.0),
        (pd.Timestamp(train_end), pd.Timestamp(val_end), "Validation", 0.10),
        (pd.Timestamp(val_end), end, "Test", 0.20),
    ]
    for left, right, label, alpha in blocks:
        ax.axvspan(left, right, color=c["positive"], alpha=alpha, linewidth=0)
        ax.text(left + (right - left) / 2, daily.max() * 1.04, label, ha="center", color=c["text"])
    ax.axvline(pd.Timestamp(train_end), color=c["muted"], linewidth=1, linestyle=":")
    ax.axvline(pd.Timestamp(val_end), color=c["muted"], linewidth=1, linestyle=":")
    ax.set(ylabel="Rentals per day", ylim=(0, daily.max() * 1.12))
    ax.set_title("Demand grows from 2011 to 2012, so the future is not like the past")
    return fig


# ---------------------------------------------------------------- Tree size / overfitting


def plot_complexity_curve(sweep: pd.DataFrame, param: str, best_value, c: dict, log_x: bool = False):
    """Train vs. validation RMSE as the tree grows.

    - Underfitting (shaded, left): validation error still more than 5 % above the best.
    - After that the validation error is flat, while training error keeps falling:
      the growing gap between the two curves is overfitting (memorising).
    """
    fig, ax = plt.subplots(figsize=(8.5, 4.4))
    x = sweep[param]
    best_rmse = sweep["val_rmse"].min()
    # First size whose validation error is within 5 % of the best one.
    plateau_start = x[sweep["val_rmse"] <= best_rmse * 1.05].iloc[0]

    ax.axvspan(x.min(), plateau_start, color=c["neutral"], alpha=0.12, linewidth=0)
    right = x >= plateau_start
    ax.fill_between(
        x[right], sweep["train_rmse"][right], sweep["val_rmse"][right], color=c["neutral"], alpha=0.18, linewidth=0
    )
    ax.plot(x, sweep["train_rmse"], color=c["neutral"], linestyle="--", marker="o", markersize=4)
    ax.plot(x, sweep["val_rmse"], color=c["primary"], marker="o", markersize=4)
    ax.scatter([best_value], [best_rmse], s=120, color=c["positive"], zorder=5, edgecolor=c["bg"], linewidth=2)
    if log_x:
        ax.set_xscale("log", base=2)

    top = sweep["val_rmse"].max()
    ax.text(x.min() * (1.1 if log_x else 1) + (0 if log_x else 0.3), top * 1.02, "Underfitting", color=c["muted"])
    gap_x = x[right].iloc[len(x[right]) * 2 // 3]
    gap_mid = sweep.loc[x == gap_x, ["train_rmse", "val_rmse"]].mean(axis=1).iloc[0]
    ax.text(gap_x, gap_mid, "Overfitting gap\n(memorising)", color=c["muted"], ha="center", va="center")
    ax.annotate(
        f"Best: {param} = {best_value}\nvalidation RMSE = {best_rmse:.1f}",
        (best_value, best_rmse),
        xytext=(0, 45),
        textcoords="offset points",
        ha="center",
        color=c["text"],
        arrowprops={"arrowstyle": "-", "color": c["muted"]},
    )
    ax.annotate(
        "Validation",
        (x.iloc[-1], sweep["val_rmse"].iloc[-1]),
        xytext=(6, -4),
        textcoords="offset points",
        color=c["text"],
    )
    ax.annotate(
        "Training",
        (x.iloc[-1], sweep["train_rmse"].iloc[-1]),
        xytext=(6, 6),
        textcoords="offset points",
        color=c["text"],
    )
    ax.set(xlabel=param, ylabel="RMSE (rentals per hour)", ylim=(0, top * 1.1))
    ax.set_title(f"Beyond {param} ≈ {plateau_start}, a bigger tree only memorises")
    return fig


def plot_cv_curve(cv: pd.DataFrame, holdout: pd.DataFrame, c: dict):
    """TimeSeriesSplit CV error vs. depth, next to the single validation block."""
    fig, ax = plt.subplots(figsize=(8.5, 4.2))
    ax.plot(
        cv["max_depth"],
        cv["cv_rmse_mean"],
        color=c["positive"],
        marker="s",
        markersize=4,
        label="Time-series CV (5 folds, mean)",
    )
    ax.fill_between(
        cv["max_depth"],
        cv["cv_rmse_mean"] - cv["cv_rmse_std"],
        cv["cv_rmse_mean"] + cv["cv_rmse_std"],
        color=c["positive"],
        alpha=0.15,
        linewidth=0,
    )
    ax.plot(
        holdout["max_depth"],
        holdout["val_rmse"],
        color=c["primary"],
        marker="o",
        markersize=4,
        label="Validation block (Jul-Sep 2012)",
    )
    ax.legend()
    ax.set(xlabel="max_depth", ylabel="RMSE (rentals per hour)")
    ax.set_title("Time-series cross-validation agrees on a medium-sized tree")
    return fig


def plot_split_curves(chrono: pd.DataFrame, random: pd.DataFrame, c: dict):
    """Validation RMSE vs. depth under random and chronological splits."""
    fig, ax = plt.subplots(figsize=(8.5, 4.2))
    ax.plot(
        chrono["max_depth"],
        chrono["val_rmse"],
        color=c["primary"],
        marker="o",
        markersize=4,
        label="Chronological validation",
    )
    ax.plot(
        random["max_depth"],
        random["val_rmse"],
        color=c["neutral"],
        linestyle="--",
        marker="o",
        markersize=4,
        label="Random validation",
    )
    ax.legend()
    ax.set(xlabel="max_depth", ylabel="Validation RMSE", ylim=(0, None))
    ax.set_title("A random split makes every tree look better than it is")
    return fig


def plot_split_comparison(results: pd.DataFrame, metric: str, c: dict):
    """Test-set metric per model: random split vs. chronological split."""
    fig, ax = plt.subplots(figsize=(8.5, 4.2))
    table = results.pivot(index="model", columns="split", values=metric).loc[MODEL_ORDER]
    y = np.arange(len(table))
    height = 0.36
    bars_r = ax.barh(y - height / 2, table["random"], height=height, color=c["neutral"], label="Random split")
    bars_c = ax.barh(
        y + height / 2, table["chronological"], height=height, color=c["primary"], label="Chronological split"
    )
    fmt = "%.2f" if metric == "r2" else "%.0f"
    ax.bar_label(bars_r, fmt=fmt, padding=4, color=c["text"])
    ax.bar_label(bars_c, fmt=fmt, padding=4, color=c["text"])
    ax.set_yticks(y, table.index)
    ax.invert_yaxis()
    ax.grid(False)
    ax.legend(loc="lower right")
    ax.set_xlabel(
        {"rmse": "Test RMSE (lower is better)", "mae": "Test MAE", "r2": "Test R² (higher is better)"}[metric]
    )
    ax.set_title("Same models, different split: random looks better than reality")
    return fig


# ---------------------------------------------------------------- Final test results

MODEL_ORDER = ["Linear regression", "Regression tree", "Gradient boosting (bonus)"]


def _model_color(model: str, c: dict) -> str:
    return {"Linear regression": c["neutral"], "Regression tree": c["primary"]}.get(model, c["positive"])


def plot_actual_vs_predicted(y_true, predictions: dict, c: dict):
    """One scatter panel per model; points on the diagonal are perfect predictions."""
    fig, axes = plt.subplots(1, len(predictions), figsize=(13, 4.3), sharex=True, sharey=True)
    limit = max(y_true.max(), max(p.max() for p in predictions.values())) * 1.05
    for ax, (name, y_pred) in zip(axes, predictions.items(), strict=True):
        ax.scatter(y_true, y_pred, s=5, alpha=0.3, color=_model_color(name, c), linewidths=0)
        ax.plot([0, limit], [0, limit], color=c["muted"], linewidth=1, linestyle=":")
        ax.set(title=name, xlabel="Actual rentals", xlim=(0, limit), ylim=(-50, limit))
        ax.grid(True, axis="both")
    axes[0].set_ylabel("Predicted rentals")
    return fig


def plot_residuals(y_true, predictions: dict, c: dict):
    """Residual (actual - predicted) vs. predicted value, one panel per model."""
    fig, axes = plt.subplots(1, len(predictions), figsize=(13, 4.3), sharey=True)
    for ax, (name, y_pred) in zip(axes, predictions.items(), strict=True):
        residuals = np.asarray(y_true) - np.asarray(y_pred)
        ax.scatter(y_pred, residuals, s=5, alpha=0.3, color=_model_color(name, c), linewidths=0)
        ax.axhline(0, color=c["muted"], linewidth=1, linestyle=":")
        ax.set(title=name, xlabel="Predicted rentals")
    axes[0].set_ylabel("Residual (actual − predicted)")
    return fig


def plot_residual_hist(y_true, predictions: dict, c: dict):
    """Distribution of residuals; a narrow bump around 0 is what we want."""
    fig, axes = plt.subplots(1, len(predictions), figsize=(13, 3.8), sharex=True, sharey=True)
    bins = np.arange(-600, 601, 25)
    for ax, (name, y_pred) in zip(axes, predictions.items(), strict=True):
        residuals = np.asarray(y_true) - np.asarray(y_pred)
        ax.hist(residuals, bins=bins, color=_model_color(name, c), edgecolor=c["bg"], linewidth=0.5)
        ax.axvline(0, color=c["muted"], linewidth=1, linestyle=":")
        ax.set(title=name, xlabel="Residual (actual − predicted)")
    axes[0].set_ylabel("Number of hours")
    return fig


def plot_test_week(dates, y_true, predictions: dict, c: dict):
    """Actual vs. predicted demand over one week of the test period."""
    fig, ax = plt.subplots(figsize=(11, 4))
    ax.plot(dates, y_true, color=c["text"], linewidth=1.6, label="Actual")
    styles = {"Linear regression": ":", "Regression tree": "--", "Gradient boosting (bonus)": "-"}
    for name, y_pred in predictions.items():
        ax.plot(dates, y_pred, color=_model_color(name, c), linestyle=styles[name], linewidth=1.6, label=name)
    ax.legend(ncols=4, loc="upper left", bbox_to_anchor=(0, 1.16))
    ax.set(ylabel="Rentals per hour", ylim=(0, None))
    fig.autofmt_xdate()
    return fig


def plot_feature_importance(importances: pd.Series, c: dict, top: int = 10):
    """Horizontal bars of the tree's feature importances (largest on top)."""
    fig, ax = plt.subplots(figsize=(8, 4.4))
    data = importances.sort_values(ascending=False).head(top)
    bars = ax.barh(data.index, data.values, color=c["primary"], height=0.6)
    ax.bar_label(bars, labels=[f"{v:.0%}" for v in data.values], padding=4, color=c["text"])
    ax.invert_yaxis()
    ax.grid(False)
    ax.set_xlabel("Share of total importance")
    ax.set_xlim(0, data.max() * 1.15)
    ax.set_title("Hour of day dominates, then temperature and year")
    return fig
