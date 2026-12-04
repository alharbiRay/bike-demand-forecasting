"""Build presentation/presentation.pptx (16:9) with python-pptx.

Run from the project root:  uv run python presentation/build_presentation.py
Every number on the slides is read from results/, never typed by hand.
Speaker notes (simple Arabic) are added under every slide.
"""

import json
import math
import random
from pathlib import Path

import pandas as pd
from lxml import etree
from PIL import Image
from pptx import Presentation
from pptx.dml.color import RGBColor
from pptx.enum.shapes import MSO_SHAPE
from pptx.enum.text import MSO_ANCHOR, PP_ALIGN
from pptx.oxml.ns import qn
from pptx.util import Emu, Inches, Pt

ROOT = Path(__file__).resolve().parents[1]
FIG = ROOT / "figures" / "dark"
RES = ROOT / "results"
OUT = ROOT / "presentation" / "presentation.pptx"

# ------------------------------------------------------------------ style
BG = RGBColor(0x2B, 0x34, 0x40)  # dark slate
CARD = RGBColor(0x34, 0x3F, 0x4D)  # slightly lighter slate for cards
TEXT = RGBColor(0xF2, 0xF4, 0xF7)  # off-white
MUTED = RGBColor(0xA9, 0xB4, 0xC2)  # soft gray
SKY = RGBColor(0x7C, 0xC4, 0xE4)  # primary accent
MINT = RGBColor(0x8F, 0xD3, 0xB6)  # positive accent (sparingly)
TRAIN = RGBColor(0x5B, 0x68, 0x79)  # neutral block colour for "train" in the split diagram

TITLE_FONT = "Lato Light"
BODY_FONT = "Lato"
SLIDE_W, SLIDE_H = Inches(13.333), Inches(7.5)
LEFT = Inches(0.85)  # left margin used by every slide
CONTENT_W = SLIDE_W - 2 * LEFT
TOTAL = 13

# ------------------------------------------------------------------ numbers
metrics = pd.read_csv(RES / "metrics.csv")
summary = json.loads((RES / "summary.json").read_text())
depth_sweep = pd.read_csv(RES / "tree_depth_sweep.csv")
importance = pd.read_csv(RES / "tree_feature_importance.csv", index_col=0)["importance"]
LR, TREE, GB = "Linear regression", "Regression tree", "Gradient boosting (bonus)"


def m(split, model, metric, set_="test"):
    row = metrics[(metrics.split == split) & (metrics.model == model) & (metrics.set == set_)]
    return float(row[metric].iloc[0])


best_depth = summary["chronological"]["best_depth"]
plateau = int(depth_sweep[depth_sweep.val_rmse <= depth_sweep.val_rmse.min() * 1.05].max_depth.iloc[0])
tree_gap = 1 - m("random", TREE, "rmse") / m("chronological", TREE, "rmse")

# ------------------------------------------------------------------ helpers
prs = Presentation()
prs.slide_width, prs.slide_height = SLIDE_W, SLIDE_H
BLANK = prs.slide_layouts[6]


def new_slide(number=True):
    slide = prs.slides.add_slide(BLANK)
    fill = slide.background.fill
    fill.solid()
    fill.fore_color.rgb = BG
    if number:
        idx = len(prs.slides)
        text(
            slide,
            SLIDE_W - Inches(1.6),
            SLIDE_H - Inches(0.6),
            Inches(0.9),
            Inches(0.3),
            f"{idx} / {TOTAL}",
            11,
            MUTED,
            align=PP_ALIGN.RIGHT,
        )
    return slide


def text(
    slide, x, y, w, h, content, size, color=TEXT, font=BODY_FONT, bold=False, align=PP_ALIGN.LEFT, anchor=MSO_ANCHOR.TOP
):
    """One text box. `content` is a string or a list of (text, color) runs."""
    box = slide.shapes.add_textbox(x, y, w, h)
    tf = box.text_frame
    tf.word_wrap = True
    tf.margin_left = tf.margin_right = tf.margin_top = tf.margin_bottom = 0
    tf.vertical_anchor = anchor
    p = tf.paragraphs[0]
    p.alignment = align
    runs = content if isinstance(content, list) else [(content, color)]
    for run_text, run_color in runs:
        run = p.add_run()
        run.text = run_text
        run.font.size, run.font.name, run.font.bold = Pt(size), font, bold
        run.font.color.rgb = run_color
    return box


def title(slide, words, subtitle=None):
    """Slide title (states the point), same place on every content slide."""
    text(slide, LEFT, Inches(0.55), CONTENT_W, Inches(0.8), words, 38, TEXT, TITLE_FONT)
    if subtitle:
        text(slide, LEFT, Inches(1.35), CONTENT_W, Inches(0.4), subtitle, 18, SKY)


def bullets(slide, x, y, w, items, size=20, gap=14, color=TEXT):
    """Short bullet list with sky-blue bullet dots."""
    box = slide.shapes.add_textbox(x, y, w, Inches(0.5) * len(items))
    tf = box.text_frame
    tf.word_wrap = True
    tf.margin_left = tf.margin_right = tf.margin_top = tf.margin_bottom = 0
    for i, item in enumerate(items):
        p = tf.paragraphs[0] if i == 0 else tf.add_paragraph()
        p.space_after = Pt(gap)
        p_pr = p._p.get_or_add_pPr()
        p_pr.set("marL", str(Inches(0.32)))
        p_pr.set("indent", str(-Inches(0.32)))
        bu_clr = etree.SubElement(p_pr, qn("a:buClr"))
        etree.SubElement(bu_clr, qn("a:srgbClr")).set("val", "7CC4E4")
        etree.SubElement(p_pr, qn("a:buFont")).set("typeface", "Arial")
        etree.SubElement(p_pr, qn("a:buChar")).set("char", "•")
        runs = item if isinstance(item, list) else [(item, color)]
        for run_text, run_color in runs:
            run = p.add_run()
            run.text = run_text
            run.font.size, run.font.name = Pt(size), BODY_FONT
            run.font.color.rgb = run_color
    return box


def card(slide, x, y, w, h, color=CARD):
    shape = slide.shapes.add_shape(MSO_SHAPE.ROUNDED_RECTANGLE, x, y, w, h)
    shape.adjustments[0] = 0.08
    shape.fill.solid()
    shape.fill.fore_color.rgb = color
    shape.line.fill.background()
    shape.shadow.inherit = False
    return shape


def stat(slide, x, y, w, value, label, color=SKY, value_size=48):
    """Big number with a small label under it."""
    text(slide, x, y, w, Inches(0.9), value, value_size, color, TITLE_FONT)
    text(slide, x, y + Inches(0.95), w, Inches(0.6), label, 16, MUTED)


def picture(slide, name, x, y, max_w, max_h):
    """Insert a dark-theme figure, scaled to fit the box and keep its shape."""
    path = FIG / f"{name}.png"
    with Image.open(path) as img:
        ratio = img.width / img.height
    w, h = max_w, int(max_w / ratio)
    if h > max_h:
        h, w = max_h, int(max_h * ratio)
    return slide.shapes.add_picture(str(path), x, y, Emu(w), Emu(h))


def stripes(slide):
    """Subtle rounded diagonal stripes in the sky-blue accent (title / closing slides).

    All stripes share one angle and are offset sideways, so they run parallel.
    """
    angle = math.radians(35)
    along = (math.cos(angle), -math.sin(angle))  # direction of the stripes (up and to the right)
    across = (math.sin(angle), math.cos(angle))  # sideways step between stripes
    cx, cy = 12.2, 1.0  # centre of the first stripe, in inches
    for i, (length, shift, alpha) in enumerate([(5.0, 0.0, 28), (4.2, 0.4, 18), (3.0, -0.2, 12)]):
        x = cx + i * 0.95 * across[0] + shift * along[0]
        y = cy + i * 0.95 * across[1] + shift * along[1]
        bar = slide.shapes.add_shape(
            MSO_SHAPE.ROUNDED_RECTANGLE, Inches(x - length / 2), Inches(y - 0.21), Inches(length), Inches(0.42)
        )
        bar.adjustments[0] = 0.5
        bar.rotation = -35
        bar.fill.solid()
        bar.fill.fore_color.rgb = SKY
        # python-pptx has no transparency setting, so we add <a:alpha> to the colour XML.
        srgb = bar.fill._xPr.find(qn("a:solidFill")).find(qn("a:srgbClr"))
        etree.SubElement(srgb, qn("a:alpha")).set("val", str(alpha * 1000))
        bar.line.fill.background()
        bar.shadow.inherit = False


def notes(slide, lines):
    slide.notes_slide.notes_text_frame.text = "\n".join(lines)


# ================================================================== 1. Title
s = new_slide(number=False)
stripes(s)
text(s, LEFT, Inches(2.2), Inches(9), Inches(1.2), "Bike Rental Demand Prediction", 46, TEXT, TITLE_FONT)
text(s, LEFT, Inches(3.35), Inches(9), Inches(0.5), "Predicting hourly demand, and testing it honestly", 22, SKY)
text(s, LEFT, Inches(4.6), Inches(9), Inches(0.4), "Rayan Alharbi (202209462)  ·  Abdulrahman Alanazi (202209256)", 18, TEXT)
text(
    s,
    LEFT,
    Inches(5.1),
    Inches(10),
    Inches(0.4),
    "CSCE 484 Introduction to Machine Learning  ·  Dr. Rejab Hajlaoui",
    16,
    MUTED,
)
text(s, LEFT, Inches(5.5), Inches(10), Inches(0.4), "University of Ha'il  ·  Project 7", 16, MUTED)
notes(
    s,
    [
        "السلام عليكم، نحن ريان وعبدالرحمن.",
        "مشروعنا هو التنبؤ بعدد الدراجات المؤجرة في كل ساعة.",
        "وسنوضح أيضاً لماذا طريقة اختبار النموذج مهمة جداً.",
    ],
)

# ================================================================== 2. Problem
s = new_slide()
title(s, "Bikes must be in the right place every hour")
bullets(
    s,
    LEFT,
    Inches(2.3),
    Inches(6.6),
    [
        "Too few bikes: customers walk away",
        "Too many bikes: wasted moving costs",
        "Goal: predict rentals for each hour",
    ],
    size=22,
    gap=22,
)
card(s, Inches(8.3), Inches(2.1), Inches(4.2), Inches(3.4))
text(s, Inches(8.7), Inches(2.45), Inches(3.4), Inches(0.4), "What we predict", 16, MUTED)
text(s, Inches(8.7), Inches(2.9), Inches(3.4), Inches(1.0), "cnt", 60, SKY, TITLE_FONT)
text(s, Inches(8.7), Inches(4.1), Inches(3.4), Inches(1.0), "bikes rented in one hour", 20, TEXT)
notes(
    s,
    [
        "شركة الدراجات تحتاج أن تعرف كم دراجة سيُطلب في كل ساعة.",
        "إذا كانت الدراجات قليلة نخسر الزبائن، وإذا كانت كثيرة نخسر المال.",
        "لذلك هدفنا التنبؤ بالعمود cnt، وهو عدد الدراجات المؤجرة في الساعة.",
    ],
)

# ================================================================== 3. Data
s = new_slide()
title(s, "Two years of real hourly rental data")
col_w = Inches(3.6)
for i, (value, label) in enumerate(
    [
        (f"{summary['n_rows']:,}", "hourly records"),
        ("2 years", "2011–2012, Washington D.C."),
        (str(summary["n_features"]), "input features"),
    ]
):
    x = LEFT + i * (col_w + Inches(0.35))
    card(s, x, Inches(2.05), col_w, Inches(1.95))
    stat(s, x + Inches(0.35), Inches(2.3), col_w - Inches(0.5), value, label)
bullets(
    s,
    LEFT,
    Inches(4.65),
    Inches(11),
    ["Time: hour, weekday, month, season, holiday", "Weather: temperature, humidity, wind, rain"],
    size=20,
)
text(
    s,
    LEFT,
    Inches(6.55),
    Inches(9),
    Inches(0.35),
    "Source: UCI Machine Learning Repository, Bike Sharing Dataset (hour.csv)",
    12,
    MUTED,
)
notes(
    s,
    [
        f"البيانات من UCI، وفيها {summary['n_rows']:,} سجل، كل سجل يمثل ساعة واحدة.",
        "تغطي سنتين كاملتين 2011 و2012 في مدينة واشنطن.",
        "المدخلات نوعان: معلومات الوقت، ومعلومات الطقس.",
    ],
)

# ================================================================== 4. EDA
s = new_slide()
title(s, "Hour, temperature and season drive demand")
pic = picture(s, "eda_overview", LEFT, Inches(1.75), CONTENT_W, Inches(3.9))
caption_y = pic.top + pic.height + Inches(0.25)
third = CONTENT_W // 3
for i, words in enumerate(["Peaks at 8:00 and 17:00", "Warmer weather, more riders", "Summer busy, winter quiet"]):
    text(s, LEFT + i * third + Inches(0.55), caption_y, third - Inches(0.6), Inches(0.5), words, 18, TEXT)
notes(
    s,
    [
        "في أيام العمل يوجد ذروتان: الساعة 8 صباحاً و5 مساءً بسبب الدوام.",
        "كلما ارتفعت الحرارة زاد عدد المستخدمين حتى حوالي 30 درجة.",
        "الصيف والخريف أعلى طلباً، والشتاء الأقل.",
        "هذه العلاقات غير خطية، وهذا مهم عند اختيار النموذج.",
    ],
)

# ================================================================== 5. Preprocessing
s = new_slide()
title(s, "We removed columns that leak the answer")
bullets(
    s,
    LEFT,
    Inches(2.2),
    Inches(6.4),
    [
        "Dropped casual and registered",
        "Dropped instant (just a row number)",
        "Date used only to sort and split",
        "Categories one-hot encoded for linear model",
    ],
    size=21,
    gap=20,
)
card(s, Inches(7.45), Inches(2.1), Inches(5.05), Inches(3.0))
text(s, Inches(7.9), Inches(2.4), Inches(3.8), Inches(0.4), "Why they leak", 16, MUTED)
text(
    s,
    Inches(7.9),
    Inches(3.0),
    Inches(3.8),
    Inches(0.6),
    [("casual + registered", TEXT), (" = ", MUTED), ("cnt", SKY)],
    24,
    font=TITLE_FONT,
)
text(
    s,
    Inches(7.9),
    Inches(3.9),
    Inches(3.8),
    Inches(1.2),
    "They are the answer itself, and unknown before the hour ends.",
    18,
    TEXT,
)
notes(
    s,
    [
        "العمودان casual و registered مجموعهما يساوي الهدف cnt تماماً.",
        "لو تركناهما سيعرف النموذج الجواب مباشرة، وهذا يسمى تسرّب البيانات.",
        "حذفنا أيضاً رقم السطر، واستخدمنا التاريخ فقط للترتيب والتقسيم.",
    ],
)

# ================================================================== 6. The trap (split diagram)
s = new_slide()
title(s, "Random splits mix the future into the past")
months = 24
cell, gap = Inches(0.3), Inches(0.07)
grid_x = Inches(3.6)
rng = random.Random(42)
random_labels = ["train"] * 18 + ["val"] * 3 + ["test"] * 3
rng.shuffle(random_labels)
time_labels = ["train"] * 18 + ["val"] * 3 + ["test"] * 3
colors = {"train": TRAIN, "val": SKY, "test": MINT}
for row, (label, labels, y) in enumerate(
    [("Random split", random_labels, Inches(2.35)), ("Time-based split", time_labels, Inches(3.85))]
):
    text(s, LEFT, y + Inches(0.02), Inches(2.6), Inches(0.4), label, 20, TEXT if row else MUTED)
    for i, kind in enumerate(labels):
        box = card(s, grid_x + i * (cell + gap), y, cell, cell, colors[kind])
        box.adjustments[0] = 0.2
# Year labels and a time arrow under the grid.
text(s, grid_x, Inches(4.45), Inches(2), Inches(0.3), "Jan 2011", 13, MUTED)
text(
    s,
    grid_x + 23 * (cell + gap) - Inches(0.6),
    Inches(4.45),
    Inches(1.0),
    Inches(0.3),
    "Dec 2012",
    13,
    MUTED,
    align=PP_ALIGN.RIGHT,
)
arrow = s.shapes.add_connector(
    1, grid_x + Inches(1.0), Inches(4.6), grid_x + 23 * (cell + gap) - Inches(0.75), Inches(4.6)
)
arrow.line.color.rgb = MUTED
arrow.line.width = Pt(1)
etree.SubElement(arrow.line._get_or_add_ln(), qn("a:tailEnd")).set("type", "triangle")
# Legend
for i, (name, key) in enumerate([("Train", "train"), ("Validation", "val"), ("Test", "test")]):
    lx = grid_x + i * Inches(1.9)
    card(s, lx, Inches(1.75), Inches(0.24), Inches(0.24), colors[key]).adjustments[0] = 0.2
    text(s, lx + Inches(0.36), Inches(1.71), Inches(1.4), Inches(0.3), name, 15, MUTED)
bullets(
    s,
    LEFT,
    Inches(5.2),
    Inches(11.5),
    ["Random: the model has already seen the future", "Time-based: learn the past, predict the future"],
    size=20,
)
notes(
    s,
    [
        "كل مربع يمثل شهراً. في التقسيم العشوائي تختلط الشهور: التدريب فيه بيانات من المستقبل.",
        "في التقسيم الزمني نتدرب على الماضي، ونختار النموذج على الصيف، ونختبر على آخر 3 أشهر.",
        "التقسيم الزمني هو الواقعي، لأن الشركة دائماً تتنبأ بالمستقبل من الماضي.",
    ],
)

# ================================================================== 7. Models
s = new_slide()
title(s, "Two required models, plus one bonus")
card_w, card_h = Inches(3.65), Inches(3.1)
models_info = [
    ("Linear Regression", "Required", SKY, ["Straight-line effects", "Simple, fast baseline"]),
    ("Regression Tree", "Required", SKY, ["Asks yes / no questions", "Size controls overfitting"]),
    ("Gradient Boosting", "Bonus", MINT, ["Many small trees", "Same honest test"]),
]
for i, (name, tag, tag_color, lines) in enumerate(models_info):
    x = LEFT + i * (card_w + Inches(0.32))
    card(s, x, Inches(2.0), card_w, card_h)
    text(s, x + Inches(0.4), Inches(2.35), card_w - Inches(0.8), Inches(0.35), tag.upper(), 14, tag_color, bold=True)
    text(s, x + Inches(0.4), Inches(2.8), card_w - Inches(0.8), Inches(0.6), name, 26, TEXT, TITLE_FONT)
    bullets(s, x + Inches(0.4), Inches(3.75), card_w - Inches(0.7), lines, size=18, gap=12)
notes(
    s,
    [
        "النموذج الأول الانحدار الخطي، بسيط ويعتبر خط الأساس.",
        "الثاني شجرة الانحدار، تقسم البيانات بأسئلة نعم أو لا، وحجمها يحدد هل تحفظ البيانات أم تتعلم.",
        "الثالث إضافي: Gradient Boosting، لنرى ماذا يحقق نموذج أقوى بنفس الاختبار الصادق.",
    ],
)

# ================================================================== 8. Tree size
s = new_slide()
title(s, "Bigger trees memorise, they don't improve")
picture(s, "tree_depth_curve", LEFT - Inches(0.1), Inches(1.9), Inches(7.3), Inches(4.4))
bullets(
    s,
    Inches(8.3),
    Inches(2.3),
    Inches(4.3),
    [
        f"Depth 1–{plateau - 1}: underfitting",
        f"From depth {plateau}: no real gain",
        "Training error drops to ~0",
        [("Validation picks ", TEXT), (f"depth {best_depth}", MINT)],
    ],
    size=19,
    gap=18,
)
notes(
    s,
    [
        "رسمنا الخطأ على بيانات التدريب والتحقق مع زيادة عمق الشجرة.",
        f"الأشجار الصغيرة ضعيفة (Underfitting)، وبعد العمق {plateau} لا يتحسن خطأ التحقق.",
        "لكن خطأ التدريب يقترب من الصفر: الشجرة تحفظ البيانات، وهذا هو Overfitting.",
        f"اخترنا العمق {best_depth} لأنه الأقل خطأً على بيانات التحقق فقط، وليس على الاختبار.",
    ],
)

# ================================================================== 9. Random vs time-based (key slide)
s = new_slide()
title(s, "Random splits look better than reality", "Regression tree, same model, tested two ways")
col = Inches(5.5)
for i, (split, name, color) in enumerate(
    [("random", "Random split", MUTED), ("chronological", "Time-based split", SKY)]
):
    x = LEFT + i * (col + Inches(0.45))
    card(s, x, Inches(2.25), col, Inches(2.75))
    text(s, x + Inches(0.45), Inches(2.5), col - Inches(0.9), Inches(0.4), name, 20, color)
    stat(
        s,
        x + Inches(0.45),
        Inches(3.15),
        Inches(2.3),
        f"{m(split, TREE, 'rmse'):.1f}",
        "RMSE (bikes / hour)",
        color,
        54,
    )
    stat(s, x + Inches(2.95), Inches(3.15), Inches(2.3), f"{m(split, TREE, 'r2'):.2f}", "R²", color, 54)
text(
    s,
    LEFT,
    Inches(5.65),
    CONTENT_W,
    Inches(0.5),
    [("The random split hides ", TEXT), (f"{tree_gap:.0%}", SKY), (" of the real error", TEXT)],
    24,
)
text(
    s,
    LEFT,
    Inches(6.25),
    Inches(10),
    Inches(0.35),
    f"Same pattern for every model: linear regression R² {m('random', LR, 'r2'):.2f} vs {m('chronological', LR, 'r2'):.2f}, "
    f"boosting R² {m('random', GB, 'r2'):.2f} vs {m('chronological', GB, 'r2'):.2f}",
    14,
    MUTED,
)
notes(
    s,
    [
        "هذه أهم شريحة: نفس النموذج ونفس البيانات، فقط طريقة التقسيم مختلفة.",
        f"التقسيم العشوائي يعطي خطأ {m('random', TREE, 'rmse'):.0f} فقط، لكن الاختبار الزمني الواقعي يعطي {m('chronological', TREE, 'rmse'):.0f}.",
        "السبب: الساعات المتجاورة متشابهة جداً، فالنموذج يرى جيران ساعة الاختبار في التدريب.",
        "الخلاصة: التقسيم العشوائي متفائل أكثر من اللازم، والزمني هو الصادق.",
    ],
)

# ================================================================== 10. Final test results
s = new_slide()
title(s, "On future data, the tree explains most of demand", "Final test: Oct–Dec 2012, used only once")
stat_w = Inches(2.4)
for i, (value, label) in enumerate(
    [
        (f"{m('chronological', TREE, 'rmse'):.1f}", "RMSE (bikes / hour)"),
        (f"{m('chronological', TREE, 'mae'):.1f}", "MAE (bikes / hour)"),
        (f"{m('chronological', TREE, 'r2'):.2f}", "R²"),
    ]
):
    stat(s, LEFT + i * stat_w, Inches(2.05), stat_w - Inches(0.2), value, label, SKY, 44)
text(
    s, LEFT + 3 * stat_w + Inches(0.2), Inches(2.1), Inches(4.2), Inches(0.4), "Regression tree (main model)", 16, MUTED
)
text(
    s,
    LEFT + 3 * stat_w + Inches(0.2),
    Inches(2.55),
    Inches(4.4),
    Inches(0.45),
    [("Linear regression  R² ", MUTED), (f"{m('chronological', LR, 'r2'):.2f}", TEXT)],
    18,
)
text(
    s,
    LEFT + 3 * stat_w + Inches(0.2),
    Inches(3.0),
    Inches(4.4),
    Inches(0.45),
    [("Bonus boosting  R² ", MUTED), (f"{m('chronological', GB, 'r2'):.2f}", MINT)],
    18,
)
picture(s, "actual_vs_predicted", LEFT, Inches(3.75), CONTENT_W, Inches(3.15))
notes(
    s,
    [
        "هذه النتيجة النهائية على آخر 3 أشهر من 2012، واستخدمنا بيانات الاختبار مرة واحدة فقط.",
        f"الشجرة تفسر حوالي {m('chronological', TREE, 'r2'):.0%} من التغير في الطلب، والانحدار الخطي {m('chronological', LR, 'r2'):.0%} فقط.",
        "في الرسم: كلما اقتربت النقاط من الخط القطري كان التنبؤ أدق.",
        "النموذج الإضافي Boosting هو الأفضل، لكنه ليس من النماذج المطلوبة.",
    ],
)

# ================================================================== 11. Feature importance
s = new_slide()
top = importance.sort_values(ascending=False)
title(s, "Hour of the day matters most")
picture(s, "feature_importance", LEFT - Inches(0.1), Inches(1.75), Inches(7.4), Inches(4.7))
labels = {"hr": "Hour of day", "temp": "Temperature", "yr": "Year (growth)", "workingday": "Working day"}
items = [[(f"{labels.get(name, name)}: ", TEXT), (f"{value:.0%}", SKY)] for name, value in top.head(4).items()]
bullets(s, Inches(8.75), Inches(2.3), Inches(3.8), items, size=21, gap=20)
notes(
    s,
    [
        f"أهم عامل هو ساعة اليوم، وحدها تمثل حوالي {top.iloc[0]:.0%} من أهمية الشجرة.",
        "بعدها درجة الحرارة، ثم السنة لأن الطلب زاد كثيراً في 2012، ثم يوم العمل.",
        "هذا يتفق مع ما رأيناه في الرسومات في البداية.",
    ],
)

# ================================================================== 12. Conclusion
s = new_slide()
title(s, "Three takeaways")
takeaways = [
    (
        "Trees beat linear regression",
        f"R² {m('chronological', TREE, 'r2'):.2f} vs {m('chronological', LR, 'r2'):.2f} on future data",
    ),
    ("Control the tree size", "Too big only memorises the training data"),
    ("Test on the future, not at random", f"Random split hid {tree_gap:.0%} of the error"),
]
for i, (head, sub) in enumerate(takeaways):
    y = Inches(2.0) + i * Inches(1.45)
    circle = s.shapes.add_shape(MSO_SHAPE.OVAL, LEFT, y, Inches(0.75), Inches(0.75))
    circle.fill.solid()
    circle.fill.fore_color.rgb = CARD
    circle.line.color.rgb = SKY
    circle.line.width = Pt(1.5)
    circle.shadow.inherit = False
    text(
        s,
        LEFT,
        y,
        Inches(0.75),
        Inches(0.75),
        str(i + 1),
        24,
        SKY,
        TITLE_FONT,
        align=PP_ALIGN.CENTER,
        anchor=MSO_ANCHOR.MIDDLE,
    )
    text(s, LEFT + Inches(1.1), y - Inches(0.02), Inches(10), Inches(0.5), head, 26, TEXT, TITLE_FONT)
    text(s, LEFT + Inches(1.1), y + Inches(0.5), Inches(10), Inches(0.4), sub, 17, MUTED)
notes(
    s,
    [
        "أولاً: الشجرة أفضل بوضوح من الانحدار الخطي لأن العلاقات غير خطية.",
        "ثانياً: يجب التحكم في حجم الشجرة حتى لا تحفظ البيانات.",
        "ثالثاً وهو الأهم: نختبر دائماً على بيانات من المستقبل، لأن التقسيم العشوائي يعطي نتائج متفائلة.",
    ],
)

# ================================================================== 13. Thank you
s = new_slide(number=False)
stripes(s)
text(s, LEFT, Inches(2.7), Inches(9), Inches(1.2), "Thank you", 54, TEXT, TITLE_FONT)
text(s, LEFT, Inches(3.9), Inches(9), Inches(0.5), "Questions?", 26, SKY)
text(s, LEFT, Inches(5.1), Inches(9), Inches(0.4), "Rayan Alharbi  ·  Abdulrahman Alanazi", 16, MUTED)
notes(s, ["شكراً لكم على الاستماع.", "يسعدنا الإجابة على أسئلتكم."])

OUT.parent.mkdir(exist_ok=True)
prs.save(OUT)
print("saved", OUT, "with", len(prs.slides), "slides")
