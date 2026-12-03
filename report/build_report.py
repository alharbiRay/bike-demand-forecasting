"""Build report/report.docx from the saved results and the light-theme figures.

Run from the project root:  uv run python report/build_report.py
Every number in the text is read from results/, never typed by hand.
"""

import json
import sys
from pathlib import Path

import pandas as pd
from docx import Document
from docx.enum.table import WD_TABLE_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Cm, Pt, RGBColor

ROOT = Path(__file__).resolve().parents[1]
sys.path.append(str(ROOT))
from src import data, features  # noqa: E402  (needs the path above)

FIG = ROOT / "figures" / "light"
RES = ROOT / "results"
OUT = ROOT / "report" / "report.docx"

TEXT = RGBColor(0x2B, 0x34, 0x40)
MUTED = RGBColor(0x5F, 0x6B, 0x7A)
ACCENT = RGBColor(0x2F, 0x7F, 0xB0)

# ------------------------------------------------------------------ numbers
metrics = pd.read_csv(RES / "metrics.csv")
summary = json.loads((RES / "summary.json").read_text())
depth_sweep = pd.read_csv(RES / "tree_depth_sweep.csv")
importance = pd.read_csv(RES / "tree_feature_importance.csv", index_col=0)["importance"].sort_values(ascending=False)


def m(split, model, set_, metric):
    row = metrics[(metrics.split == split) & (metrics.model == model) & (metrics.set == set_)]
    return float(row[metric].iloc[0])


LR, TREE, GB = "Linear regression", "Regression tree", "Gradient boosting (bonus)"
best_depth = summary["chronological"]["best_depth"]
plateau = depth_sweep[depth_sweep.val_rmse <= depth_sweep.val_rmse.min() * 1.05].max_depth.iloc[0]
d25 = depth_sweep[depth_sweep.max_depth == 25].iloc[0]
random_sweep = pd.read_csv(RES / "tree_depth_sweep_random.csv").set_index("max_depth")["val_rmse"]


def rd(depth):  # random-split validation RMSE at a given depth
    return random_sweep[depth]


def cd(depth):  # chronological validation RMSE at a given depth
    return depth_sweep.set_index("max_depth")["val_rmse"][depth]


tree_gap = 1 - m("random", TREE, "test", "rmse") / m("chronological", TREE, "test", "rmse")
clean = features.clean_data(data.load_hour_data())
n_onehot = len(features.make_onehot_preprocessor().fit(clean[features.FEATURES]).get_feature_names_out())
growth = summary["mean_cnt_2012"] / summary["mean_cnt_2011"] - 1

# ------------------------------------------------------------------ document helpers
doc = Document()
section = doc.sections[0]
section.page_height, section.page_width = Cm(29.7), Cm(21.0)  # A4
for side in ("left_margin", "right_margin"):
    setattr(section, side, Cm(2.3))
section.top_margin = section.bottom_margin = Cm(2.0)

normal = doc.styles["Normal"]
normal.font.name = "Calibri"
normal.element.rPr.rFonts.set(qn("w:eastAsia"), "Calibri")
normal.font.size = Pt(11)
normal.font.color.rgb = TEXT
normal.paragraph_format.space_after = Pt(5)
normal.paragraph_format.line_spacing = 1.12

for level, size in ((1, 14), (2, 12)):
    style = doc.styles[f"Heading {level}"]
    style.font.name = "Calibri Light"
    style.element.rPr.rFonts.set(qn("w:asciiTheme"), "")  # stop the theme font from overriding ours
    style.font.size = Pt(size)
    style.font.bold = False
    style.font.color.rgb = ACCENT
    style.paragraph_format.space_before = Pt(12 if level == 1 else 8)
    style.paragraph_format.space_after = Pt(4)
    style.paragraph_format.keep_with_next = True


def heading(text, level=1):
    doc.add_heading(text, level=level)


def para(text, italic=False, size=None, color=None, align=None, after=None):
    p = doc.add_paragraph()
    run = p.add_run(text)
    run.italic = italic
    if size:
        run.font.size = Pt(size)
    if color:
        run.font.color.rgb = color
    if align:
        p.alignment = align
    if after is not None:
        p.paragraph_format.space_after = Pt(after)
    return p


def rich(parts):
    """Paragraph from [(text, bold), ...] pieces."""
    p = doc.add_paragraph()
    for text, bold in parts:
        p.add_run(text).bold = bold
    return p


def bullets(items):
    for item in items:
        p = doc.add_paragraph(style="List Bullet")
        p.paragraph_format.space_after = Pt(2)
        if isinstance(item, tuple):
            p.add_run(item[0]).bold = True
            p.add_run(item[1])
        else:
            p.add_run(item)


def figure(name, width_cm, caption):
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p.paragraph_format.keep_with_next = True
    p.paragraph_format.space_after = Pt(0)
    p.add_run().add_picture(str(FIG / f"{name}.png"), width=Cm(width_cm))
    para(caption, italic=True, size=9, color=MUTED, align=WD_ALIGN_PARAGRAPH.CENTER, after=8)


def shade(cell, hex_fill):
    tc_pr = cell._tc.get_or_add_tcPr()
    shd = OxmlElement("w:shd")
    shd.set(qn("w:val"), "clear")
    shd.set(qn("w:color"), "auto")
    shd.set(qn("w:fill"), hex_fill)
    tc_pr.append(shd)


def table(header, rows, widths_cm, bold_rows=()):
    t = doc.add_table(rows=1 + len(rows), cols=len(header))
    t.style = "Table Grid"
    t.alignment = WD_TABLE_ALIGNMENT.CENTER
    for r, values in enumerate([header, *rows]):
        for c, value in enumerate(values):
            cell = t.cell(r, c)
            cell.width = Cm(widths_cm[c])
            cell.text = ""
            p = cell.paragraphs[0]
            p.paragraph_format.space_after = Pt(1)
            p.alignment = WD_ALIGN_PARAGRAPH.LEFT if c == 0 else WD_ALIGN_PARAGRAPH.CENTER
            run = p.add_run(str(value))
            run.font.size = Pt(9.5)
            run.bold = r == 0 or (r - 1) in bold_rows
            if r == 0:
                shade(cell, "E8EEF4")
    doc.add_paragraph().paragraph_format.space_after = Pt(2)
    return t


# ------------------------------------------------------------------ title block
title = para("Bike Rental Demand Prediction", size=22, color=TEXT, after=0)
title.runs[0].font.name = "Calibri Light"
para(
    "Predicting hourly bike rentals, and why honest (time-based) evaluation matters",
    size=12,
    color=ACCENT,
    after=2,
)
para(
    "CSCE 484 – Introduction to Machine Learning · Project 7 · University of Ha'il · Instructor: Dr. Rejab Hajlaoui",
    size=9.5,
    color=MUTED,
    after=0,
)
para("Team: Rayan Alharbi (202209462) and [COLLEAGUE NAME] ([ID])", size=9.5, color=MUTED, after=10)

# ------------------------------------------------------------------ 1. Problem
heading("1. Problem definition")
para(
    "A bike-sharing company must place the right number of bikes at its stations every hour. Too few bikes lose "
    "customers; too many waste money on moving and storing bikes. The task is a regression problem: predict cnt, "
    "the total number of bikes rented in one hour, from calendar and weather information known in advance. "
    "Because the model will always be used to predict the future from the past, the evaluation must copy that "
    "situation. A second goal of this project is therefore to show how much the choice of data split changes the "
    "measured performance."
)

# ------------------------------------------------------------------ 2. Dataset
heading("2. Dataset")
para(
    f"We use the UCI Bike Sharing Dataset (hour.csv), recorded by Capital Bikeshare in Washington D.C. It has "
    f"{summary['n_rows']:,} hourly rows from 1 January 2011 to 31 December 2012 and 17 columns: a date (dteday), "
    "calendar fields (season, yr, mnth, hr, holiday, weekday, workingday), weather (weathersit, temp, atemp, hum, "
    "windspeed) and three counts (casual, registered and their sum cnt). The data has no missing values and no "
    "duplicate rows; a few hours are simply absent (two full years would have 17,544 hours). The data is downloaded "
    "with Python directly from the UCI repository. The season codes follow the calendar (code 1 starts on 1 January), "
    "so we label them Winter, Spring, Summer and Fall."
)

# ------------------------------------------------------------------ 3. Preprocessing
heading("3. Preprocessing")
bullets(
    [
        (
            "Leakage removal. ",
            "casual + registered equals cnt in every row, so these columns reveal the answer. They are unknown "
            "before the hour happens, so we drop them.",
        ),
        ("ID removal. ", "instant is only a row number and is dropped."),
        (
            "Date handling. ",
            "dteday is used only to sort the rows and to split by time, never as a model input. Its useful parts "
            "(year, month, weekday) are already separate columns.",
        ),
        (
            "Categorical encoding. ",
            "season, weathersit, weekday, mnth and hr are labels, not amounts. A scikit-learn Pipeline with a "
            "ColumnTransformer one-hot encodes them for linear regression "
            f"({len(features.FEATURES)} inputs become {n_onehot} columns). Trees keep "
            "the integer codes, because they split on thresholds and do not assume a straight line.",
        ),
    ]
)
para(
    "Putting every step inside a Pipeline guarantees that training, validation and test data are processed in "
    "exactly the same way. All random seeds are fixed (random_state = 42), so every result is reproducible."
)

# ------------------------------------------------------------------ 4. EDA
heading("4. Exploratory data analysis")
para(
    "Figure 1 shows the three required views. On working days demand has two sharp commuter peaks (around 8:00 and "
    "17:00–18:00), while weekends show a smooth midday hill. Demand rises steadily with temperature and levels off "
    "above about 30 °C. Summer and fall are the busiest seasons and winter has about half their demand. All three "
    "effects are clearly non-linear, which already suggests that a tree-based model will fit better than a straight line."
)
figure("eda_overview", 16.4, "Figure 1 – Average hourly rentals by hour of day, by temperature and by season.")
para(
    f"Figure 2 shows daily totals over the two years. Demand grew strongly: the average rose from "
    f"{summary['mean_cnt_2011']:.0f} rentals per hour in 2011 to {summary['mean_cnt_2012']:.0f} in 2012 "
    f"(+{growth:.0%}). The future is therefore not a copy of the past, which is central to the split discussion below."
)
figure(
    "daily_timeline",
    16.4,
    "Figure 2 – Daily rentals with the chronological train / validation / test blocks.",
)

# ------------------------------------------------------------------ 5. Split strategy
heading("5. Split strategy")
rows = summary["rows"]
table(
    ["Block", "Period", "Rows", "Used for"],
    [
        ["Train", "2011-01-01 → 2012-06-30", f"{rows['train']:,}", "fitting the models"],
        ["Validation", "2012-07-01 → 2012-09-30", f"{rows['validation']:,}", "choosing models and settings"],
        ["Test", "2012-10-01 → 2012-12-31", f"{rows['test']:,}", "one final evaluation, used once"],
    ],
    [2.6, 5.2, 2.0, 6.0],
)
para(
    "The chronological (block) split is our main and realistic evaluation: the model learns from the past, is tuned "
    "on the following quarter and is finally tested on the last quarter, which it has never seen. For comparison we "
    "also build a random split with the same sizes, where rows are shuffled (random_state = 42) so that past and "
    "future hours are mixed in all three sets. In both cases the test set is never used for tuning or model selection. "
    "After tuning, each chosen model is refitted on train + validation (all data before the test period) and then "
    "scored on the test set exactly once."
)

# ------------------------------------------------------------------ 6. Models
heading("6. Models")
bullets(
    [
        (
            "Linear regression (required). ",
            "A weighted sum of the one-hot encoded inputs. Simple and fast, but it can only draw straight-line effects.",
        ),
        (
            "Regression tree (required). ",
            "A DecisionTreeRegressor that splits the data with yes/no questions (for example 'hr ≤ 6.5') and "
            "predicts the average of each final leaf. Its size controls the balance between under- and overfitting.",
        ),
        (
            "Gradient boosting (bonus, extra). ",
            "HistGradientBoostingRegressor adds many small trees, each correcting the errors of the previous ones. "
            "It is included only to show what a stronger model reaches under the same honest split.",
        ),
    ]
)

# ------------------------------------------------------------------ 7. Tuning & overfitting
heading("7. Tuning and overfitting analysis")
para(
    f"We grew trees with max_depth from 1 to 25 and measured RMSE on the training and validation data (Figure 3). "
    f"Shallow trees (depth 1–{plateau - 1}) underfit: both errors are high. From depth ≈ {plateau} the validation "
    f"error stops improving and stays between about {depth_sweep[depth_sweep.max_depth >= plateau].val_rmse.min():.0f} "
    f"and {depth_sweep[depth_sweep.max_depth >= plateau].val_rmse.max():.0f}, while the training error keeps falling "
    f"towards zero (a depth-25 tree has {int(d25.n_leaves):,} leaves for {rows['train']:,} training rows and a "
    f"training RMSE of only {d25.train_rmse:.1f}). This growing gap is overfitting: the tree memorises single hours "
    f"instead of learning general patterns. The lowest validation RMSE ({depth_sweep.val_rmse.min():.1f}) is at "
    f"depth {best_depth}."
)
figure(
    "tree_depth_curve",
    13.5,
    "Figure 3 – Training vs. validation RMSE as tree depth grows (chronological split).",
)
para(
    f"We also limited the tree by number of leaves (2 to 4,096); the best was {summary['chronological']['best_leaves']} "
    f"leaves with nearly the same validation error, which shows that a much smaller tree is almost as good. As a second "
    f"opinion, 5-fold TimeSeriesSplit cross-validation inside the training period (each fold validates on the months "
    f"right after its training months) gave the same picture, with its best depth at "
    f"{summary['chronological']['best_cv_depth']}. Following the rule fixed in advance — lowest validation RMSE — the "
    f"final tree uses max_depth = {best_depth}. For the bonus model a small grid (learning rate × leaves) was scored on "
    f"the same validation block. For linear regression, one-hot encoding was clearly better on validation than "
    f"integer codes. The test block was not touched during any of these steps."
)

# ------------------------------------------------------------------ 8. Random vs chronological
heading("8. Random vs. chronological comparison")
para(
    f"We repeated the full procedure (tuning on validation, refitting, testing once) on the random split. Table 1 and "
    f"Figure 4 compare the test results. Every model looks better with the random split. For the regression tree the "
    f"random split reports an RMSE about {tree_gap:.0%} lower than the honest chronological result."
)


def results_rows(split_order):
    out = []
    for model in (LR, TREE, GB):
        row = [model]
        for split in split_order:
            row += [
                f"{m(split, model, 'test', 'rmse'):.1f}",
                f"{m(split, model, 'test', 'mae'):.1f}",
                f"{m(split, model, 'test', 'r2'):.3f}",
            ]
        out.append(row)
    return out


para("Table 1 – Test-set results (RMSE and MAE in rentals per hour).", italic=True, size=9, color=MUTED, after=2)
table(
    ["Model", "Chrono RMSE", "Chrono MAE", "Chrono R²", "Random RMSE", "Random MAE", "Random R²"],
    results_rows(["chronological", "random"]),
    [4.6, 2.0, 2.0, 1.9, 2.0, 2.0, 1.9],
)
figure(
    "split_comparison_rmse",
    12.5,
    "Figure 4 – Test RMSE of the same models under a random and a chronological split.",
)

# ------------------------------------------------------------------ 9. Final test results
heading("9. Final test results (chronological, Oct–Dec 2012)")
para(
    f"On the future test block the regression tree reaches RMSE {m('chronological', TREE, 'test', 'rmse'):.1f}, "
    f"MAE {m('chronological', TREE, 'test', 'mae'):.1f} and R² {m('chronological', TREE, 'test', 'r2'):.2f}, clearly "
    f"better than linear regression (RMSE {m('chronological', LR, 'test', 'rmse'):.1f}, R² "
    f"{m('chronological', LR, 'test', 'r2'):.2f}). The bonus gradient boosting model is best "
    f"(RMSE {m('chronological', GB, 'test', 'rmse'):.1f}, R² {m('chronological', GB, 'test', 'r2'):.2f}). "
    f"For scale, the average demand in the test period is {summary['mean_cnt_test']:.0f} rentals per hour."
)
figure("actual_vs_predicted", 16.4, "Figure 5 – Actual vs. predicted rentals on the test block (diagonal = perfect).")
figure("residuals", 16.4, "Figure 6 – Residuals (actual − predicted) vs. predicted value on the test block.")
para(
    "The residual plots explain the gap. Linear regression shows a clear pattern: it under-predicts busy hours, "
    "over-predicts quiet ones and even predicts negative rentals, because a straight-line model cannot follow the rush-"
    "hour peaks. The tree has no strong pattern, but its predictions come in steps (each leaf predicts one value). "
    "Gradient boosting has the narrowest, most centred residuals."
)
top = importance.head(4)
para(
    "Feature importance of the final tree (Figure 7) confirms the EDA: "
    + ", ".join(f"{name} ({value:.0%})" for name, value in top.items())
    + " carry most of the information. Hour of day alone explains the largest share, and yr captures the growth "
    "between the two years."
)
figure("feature_importance", 11.5, "Figure 7 – Feature importance of the final regression tree.")

# ------------------------------------------------------------------ 10. Discussion
heading("10. Discussion: why a random split is optimistic")
bullets(
    [
        (
            "Neighbouring hours are almost identical. ",
            "Demand at 17:00 is very close to 16:00 and 18:00 on the same day. With a random split those neighbours "
            "are in the training set, so the model can look up the answer rather than predict it. Memorising trees "
            f"profit most: growing from depth 9 to 15 lowers the random validation RMSE from {rd(9):.1f} to "
            f"{rd(15):.1f}, but leaves the chronological one unchanged ({cd(9):.1f} → {cd(15):.1f}).",
        ),
        (
            "The future leaks into the past. ",
            "Random training data already contains hours from the test months, so the model knows the 2012 demand "
            "level and that season's weather before it is tested.",
        ),
        (
            "Trends and surprises are hidden. ",
            "Demand grew strongly between 2011 and 2012, and the test block contains unusual days such as the sharp "
            "drop at the end of October 2012 (Hurricane Sandy). A chronological test includes these; a random split "
            "spreads them over all sets.",
        ),
        (
            "It does not match real use. ",
            "The company predicts tomorrow from yesterday. Only the chronological evaluation copies that situation, "
            "so it is the number we report.",
        ),
    ]
)

# ------------------------------------------------------------------ 11. Conclusion
heading("11. Conclusion")
para(
    f"Hourly bike demand is driven mainly by the hour of the day, temperature, the growth trend and the type of day, "
    f"and these effects are non-linear. A regression tree clearly beats linear regression (test R² "
    f"{m('chronological', TREE, 'test', 'r2'):.2f} vs. {m('chronological', LR, 'test', 'r2'):.2f}), but its size "
    f"must be controlled: small trees underfit and very large trees only memorise. Most importantly, a random split "
    f"makes every model look better than it really is. Tuning on a validation block and testing once on a future block "
    f"gives the honest estimate a bike company can rely on. The bonus gradient boosting model shows that a stronger "
    f"model improves the honest result further (R² {m('chronological', GB, 'test', 'r2'):.2f})."
)

OUT.parent.mkdir(exist_ok=True)
doc.save(OUT)
print("saved", OUT)
