# Bike Rental Demand Prediction

Predicting how many bikes are rented **each hour**, and showing why the way you test a forecasting model matters as much as the model itself.

> CSCE 484 – Introduction to Machine Learning · Project 7 · University of Ha'il · Dr. Rejab Hajlaoui
> Team: Rayan Alharbi (202209462) and [COLLEAGUE NAME] ([ID])

**Deliverables:** [Report (PDF)](report/report.pdf) · [Slides (PDF)](presentation/presentation.pdf) · [Notebook](notebooks/bike_demand.ipynb) · [Speaker guide (Arabic)](presentation/speaker_guide.md)

![Training vs validation error as the tree grows](figures/light/tree_depth_curve.png)

## Key finding

The same regression tree scores **R² = 0.90** when tested on a random split, but only **R² = 0.80** on future data it has never seen.
A random split hides **38 %** of the real error, because neighbouring hours (almost identical) end up in both training and test data, and the model has already "seen" the future.
The honest number is the chronological one.

## Problem

A bike-sharing company must place the right number of bikes at its stations every hour. Too few bikes lose customers; too many waste money.
The task is regression: predict `cnt` (bikes rented in one hour) from calendar and weather information.

## Data

[UCI Bike Sharing Dataset](https://archive.ics.uci.edu/dataset/275/bike+sharing+dataset), `hour.csv`, Capital Bikeshare, Washington D.C.
17,379 hourly records from 2011-01-01 to 2012-12-31. Downloaded automatically by `src/data.py`.

## Method

`Data → Preprocessing → Training → Validation → Testing → Evaluation → Interpretation`

| Step | What we did |
|---|---|
| Preprocessing | Dropped `casual` and `registered` (they sum to `cnt` = leakage) and `instant` (row id). `dteday` is used only to sort and split. Categorical columns are one-hot encoded for linear regression inside a scikit-learn `Pipeline` + `ColumnTransformer`. |
| Split (main) | **Chronological**: train 2011-01-01 → 2012-06-30, validation Jul–Sep 2012, test Oct–Dec 2012. |
| Split (comparison) | **Random**: same sizes, shuffled, `random_state=42`. |
| Models | Linear regression, regression tree (required); HistGradientBoosting (bonus). |
| Tuning | Tree size swept over `max_depth` 1–25 and `max_leaf_nodes` 2–4096; `TimeSeriesSplit` CV on the training period as a second check. All choices made on **validation data only**. |
| Testing | Chosen models refitted on train + validation, then scored on the test block **once**. |

## Results (test set)

| Model | Chronological RMSE | MAE | R² | Random RMSE | MAE | R² |
|---|---|---|---|---|---|---|
| Linear regression | 121.4 | 89.2 | 0.637 | 99.7 | 74.3 | 0.675 |
| Regression tree | 89.8 | 58.2 | 0.801 | 55.5 | 31.6 | 0.899 |
| Gradient boosting (bonus) | 68.4 | 44.8 | 0.885 | 37.0 | 22.3 | 0.955 |

RMSE and MAE are in rentals per hour. Full table: [`results/metrics.csv`](results/metrics.csv).

<p>
  <img src="figures/light/split_comparison_rmse.png" width="49%">
  <img src="figures/light/feature_importance.png" width="49%">
</p>

![Actual vs predicted on the test block](figures/light/actual_vs_predicted.png)

**What drives demand:** hour of day (61 % of the tree's importance), temperature, the 2011→2012 growth (`yr`) and working day.
**Overfitting:** beyond depth ≈ 9 the validation error stays flat while the training error falls to ~0. Bigger trees only memorise.

## Repository

```
bike-demand-forecasting/
├── notebooks/bike_demand.ipynb   # the full analysis, top to bottom
├── src/
│   ├── data.py        # download + load hour.csv
│   ├── features.py    # cleaning, feature lists, splits, preprocessing
│   ├── models.py      # model builders, tree-size sweeps, time-series CV
│   ├── evaluate.py    # RMSE / MAE / R²
│   └── plots.py       # every figure, in a light (report) and dark (slides) theme
├── figures/light/ , figures/dark/   # PNG, 200 dpi
├── results/           # metrics.csv, sweeps, feature importance, summary.json
├── report/            # report.docx, report.pdf, build_report.py, export_pdf.ps1
└── presentation/      # presentation.pptx, presentation.pdf, build_presentation.py,
                       # finalize.ps1, speaker_guide.md
```

## How to run

Requires [uv](https://docs.astral.sh/uv/). Python 3.12 is installed automatically.

```powershell
uv sync
uv run jupyter nbconvert --to notebook --execute --inplace notebooks/bike_demand.ipynb   # data, models, figures, results
uv run python report/build_report.py                                                     # report/report.docx
uv run python presentation/build_presentation.py                                         # presentation/presentation.pptx
```

Optional (Windows + Microsoft Office), to make the PDF copies:

```powershell
powershell -ExecutionPolicy Bypass -File report\export_pdf.ps1        # report/report.pdf
powershell -ExecutionPolicy Bypass -File presentation\finalize.ps1    # embeds Lato in the deck, presentation/presentation.pdf
```

To open the notebook interactively: `uv run jupyter lab`.

All random seeds are fixed (`random_state=42`), so every run gives the same numbers.

Fonts: [Lato](https://fonts.google.com/specimen/Lato) (SIL Open Font License, see `assets/fonts/OFL.txt`).
