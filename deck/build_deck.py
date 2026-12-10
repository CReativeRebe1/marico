"""Build the two submission decks:  python deck/build_deck.py

deck/Marico_Saathi_Solution.pptx     5 slides: solution, architecture, tech stack, integrations
deck/Marico_Saathi_Scalability.pptx  3 slides: pilot to 5 lakh retailers across geographies and languages

Numbers come from the synthetic workbook and app/business.py, so the decks stay in step with the app.
"""
import json
import sys
from collections import Counter
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from pptx import Presentation
from pptx.chart.data import CategoryChartData
from pptx.dml.color import RGBColor
from pptx.enum.chart import XL_CHART_TYPE, XL_LABEL_POSITION
from pptx.enum.shapes import MSO_SHAPE
from pptx.enum.text import MSO_ANCHOR, PP_ALIGN
from pptx.util import Inches, Pt

from app import business
from app.agent import tools
from app.data.loader import load_repo

OUT_DIR = Path(__file__).resolve().parent
SCORECARD = OUT_DIR.parent / "docs" / "scorecard.json"

# Palette: deep ink navy, coconut-leaf green, marigold accent.
INK = RGBColor(0x10, 0x24, 0x3E)
INK_2 = RGBColor(0x1B, 0x35, 0x56)
GREEN = RGBColor(0x0E, 0x7C, 0x66)
GREEN_TINT = RGBColor(0xE3, 0xF2, 0xED)
GOLD = RGBColor(0xF2, 0x9F, 0x05)
GOLD_TINT = RGBColor(0xFD, 0xF1, 0xDA)
CORAL = RGBColor(0xC8, 0x55, 0x3D)
CORAL_TINT = RGBColor(0xFA, 0xE8, 0xE3)
SLATE = RGBColor(0x5B, 0x6B, 0x7F)
LINE = RGBColor(0xD5, 0xDC, 0xE4)
CARD = RGBColor(0xF4, 0xF6, 0xF9)
WHITE = RGBColor(0xFF, 0xFF, 0xFF)
PALE = RGBColor(0xC9, 0xD6, 0xE3)
FONT, MONO = "Calibri", "Consolas"


# ---------- drawing helpers ----------

def box(slide, x, y, w, h, fill=None, line=None, shape=MSO_SHAPE.RECTANGLE, radius=None, name=None):
    s = slide.shapes.add_shape(shape, Inches(x), Inches(y), Inches(w), Inches(h))
    if fill is None:
        s.fill.background()
    else:
        s.fill.solid()
        s.fill.fore_color.rgb = fill
    if line is None:
        s.line.fill.background()
    else:
        s.line.color.rgb = line
        s.line.width = Pt(1)
    if radius is not None and shape == MSO_SHAPE.ROUNDED_RECTANGLE:
        s.adjustments[0] = radius
    s.shadow.inherit = False
    if name:
        s.name = name
    s.text_frame.text = ""
    return s


def text(slide, x, y, w, h, paras, size=14, color=INK, bold=False, align=PP_ALIGN.LEFT, anchor=MSO_ANCHOR.TOP,
         font=FONT, spacing=4, margin=0.0, italic=False):
    """paras: str, or a list of paragraphs; each paragraph is str or a list of (text, {options}) runs."""
    tb = slide.shapes.add_textbox(Inches(x), Inches(y), Inches(w), Inches(h))
    fill_frame(tb.text_frame, paras, size, color, bold, align, anchor, font, spacing, margin, italic)
    return tb


def fill_frame(tf, paras, size=14, color=INK, bold=False, align=PP_ALIGN.LEFT, anchor=MSO_ANCHOR.TOP, font=FONT,
               spacing=4, margin=0.0, italic=False):
    tf.word_wrap = True
    tf.vertical_anchor = anchor
    tf.margin_left = tf.margin_right = tf.margin_top = tf.margin_bottom = Inches(margin)
    if isinstance(paras, str):
        paras = [paras]
    for i, para in enumerate(paras):
        p = tf.paragraphs[0] if i == 0 else tf.add_paragraph()
        p.alignment = align
        p.space_after = Pt(spacing)
        runs = [(para, {})] if isinstance(para, str) else para
        for t, o in runs:
            r = p.add_run()
            r.text = t
            f = r.font
            f.name = o.get("font", font)
            f.size = Pt(o.get("size", size))
            f.bold = o.get("bold", bold)
            f.italic = o.get("italic", italic)
            f.color.rgb = o.get("color", color)


def card(slide, x, y, w, h, fill=CARD, line=None, radius=0.08, name=None):
    return box(slide, x, y, w, h, fill, line, MSO_SHAPE.ROUNDED_RECTANGLE, radius, name)


def badge(slide, x, y, d, label, fill=GREEN, color=WHITE, size=13):
    c = box(slide, x, y, d, d, fill, None, MSO_SHAPE.OVAL)
    fill_frame(c.text_frame, label, size, color, True, PP_ALIGN.CENTER, MSO_ANCHOR.MIDDLE)
    return c


def arrow(slide, x, y, w, h, kind=MSO_SHAPE.RIGHT_ARROW, fill=LINE):
    return box(slide, x, y, w, h, fill, None, kind)


def header(slide, kicker, title, dark=False):
    text(slide, 0.6, 0.34, 12.1, 0.3, kicker.upper(), 12, GOLD if dark else GREEN, True)
    text(slide, 0.6, 0.62, 12.1, 0.75, title, 28, WHITE if dark else INK, True)


def footer(slide, label, n, total, dark=False):
    color = PALE if dark else SLATE
    text(slide, 0.6, 7.03, 4, 0.3, f"Marico Saathi  ·  {label}", 10, color)
    text(slide, 4.17, 7.03, 5.0, 0.3, "Yogendra Patel : 2025201098", 10, color, align=PP_ALIGN.CENTER)
    text(slide, 11.73, 7.03, 1.0, 0.3, f"{n} / {total}", 10, color, align=PP_ALIGN.RIGHT)


def background(slide, color):
    bg = slide.background.fill
    bg.solid()
    bg.fore_color.rgb = color


def style_chart(chart, colors, number_format='0', label_color=INK, show_legend=False, font_size=12):
    chart.has_legend = show_legend
    chart.has_title = False
    chart.font.name = FONT
    chart.font.size = Pt(font_size)
    chart.font.color.rgb = SLATE
    plot = chart.plots[0]
    plot.gap_width = 60
    plot.has_data_labels = True
    labels = plot.data_labels
    labels.number_format = number_format
    labels.number_format_is_linked = False
    labels.font.size = Pt(font_size)
    labels.font.bold = True
    labels.font.color.rgb = label_color
    labels.position = XL_LABEL_POSITION.OUTSIDE_END
    va = chart.value_axis
    va.visible = False
    va.has_major_gridlines = False
    ca = chart.category_axis
    ca.format.line.color.rgb = LINE
    ca.tick_labels.font.size = Pt(font_size)
    ca.tick_labels.font.color.rgb = SLATE
    ca.has_major_gridlines = False
    series = plot.series[0]
    for i, color in enumerate(colors):
        point = series.points[i]
        point.format.fill.solid()
        point.format.fill.fore_color.rgb = color


def notes(slide, body):
    slide.notes_slide.notes_text_frame.text = body


def new_deck():
    deck = Presentation()
    deck.slide_width, deck.slide_height = Inches(13.333), Inches(7.5)
    return deck


def blank(deck):
    return deck.slides.add_slide(deck.slide_layouts[6])


# ---------- facts ----------

def facts():
    repo = load_repo()
    case = business.case(repo)
    quality = repo.quality_report()
    results = json.loads(SCORECARD.read_text(encoding="utf8"))["results"] if SCORECARD.exists() else {}
    windows = Counter(r.window for r in repo.retailers.values())
    return {"repo": repo, "case": case, "quality": quality, "tools": len(tools.DECLARATIONS),
            "passed": sum(v["passed"] for v in results.values()), "scenarios": len(results),
            "windows": dict(sorted(windows.items())), "p": repo.products, "stock": repo.stock}


# ---------- solution deck (5 slides) ----------

def s_cover(deck, f, n, total):
    s = blank(deck)
    background(s, INK)
    text(s, 0.7, 0.55, 7.6, 0.3, "AI-POWERED GENERAL TRADE TELECALLING", 12, GOLD, True)
    text(s, 0.7, 0.85, 7.6, 0.95, "Marico Saathi", 54, WHITE, True)
    text(s, 0.7, 1.85, 7.4, 1.6,
         "An AI sales rep that calls General Trade retailers in their own language, recommends from purchase "
         "history and books stock-checked, confirmed orders straight into the distributor's system.", 19, PALE,
         spacing=0)

    # A short call, as the retailer hears it.
    bubbles = [
        ("AI", "Namaste ji, Marico aur Shree Balaji Distributors ki taraf se. Modern Kirana Store se baat ho rahi hai?",
         INK_2, PALE, 8.55),
        ("Retailer", "Haan ji. Parachute 500 ml ke 15 bhej do.", GREEN, WHITE, 9.55),
        ("AI", "Parachute 500 ml ke 15 pieces, kul ₹2,640. Confirm kar doon?", INK_2, PALE, 8.55),
    ]
    y = 0.62
    for who, said, fill, color, x in bubbles:
        h = 0.92 if len(said) > 60 else 0.62
        b = card(s, x, y, 3.2 if x > 9 else 4.2, h, fill, radius=0.18)
        fill_frame(b.text_frame, [[(who + "  ", {"bold": True, "color": GOLD, "size": 11}), (said, {})]], 12, color,
                   anchor=MSO_ANCHOR.MIDDLE, margin=0.12)
        y += h + 0.14
    pill = card(s, 8.55, y + 0.02, 4.2, 0.42, GREEN_TINT, radius=0.5)
    fill_frame(pill.text_frame, "✓  Order confirmed  ·  pushed to distributor OMS", 12, GREEN, True, PP_ALIGN.CENTER,
               MSO_ANCHOR.MIDDLE)

    q = f["quality"]
    stats = [(str(len(q["languages"])), "retailer languages\nin the data"),
             (str(f["tools"]), "agent tools; code\nmakes every decision"),
             ("6", "safety gates\nenforced in code"),
             (f"{f['passed']}/{f['scenarios']}", "test scenarios passed\nin the last live run"),
             ("93", "automated tests\npassing")]
    w, gap, x0 = 2.29, 0.15, 0.7
    for i, (big, small) in enumerate(stats):
        x = x0 + i * (w + gap)
        c = card(s, x, 3.75, w, 1.45, INK_2, radius=0.1)
        text(s, x + 0.2, 3.85, w - 0.4, 0.62, big, 34, GOLD, True)
        text(s, x + 0.2, 4.5, w - 0.4, 0.65, small, 12, PALE, spacing=0)

    steps = ["Plan the call", "Greet & verify", "Discover needs", "Build the cart", "Recommend", "Read back",
             "Confirm & push"]
    cw, x = 1.78, 0.7
    for i, step in enumerate(steps):
        shape = MSO_SHAPE.PENTAGON if i == 0 else MSO_SHAPE.CHEVRON
        c = box(s, x + i * (cw - 0.08), 5.6, cw, 0.62, GREEN if i % 2 == 0 else RGBColor(0x0B, 0x66, 0x54), None,
                shape)
        fill_frame(c.text_frame, step, 12, WHITE, True, PP_ALIGN.CENTER, MSO_ANCHOR.MIDDLE)
    text(s, 0.7, 6.4, 12, 0.5,
         f"Built and tested on the challenge's synthetic data: {q['retailers']} retailers, {q['products']} SKUs, "
         f"10 distributors, {q['history_rows']:,} purchase rows. Scenario score from the last full live run "
         "(Dec 2026).", 11, PALE, spacing=0)
    footer(s, "Solution", n, total, dark=True)
    notes(s, "Saathi is a working voice agent, not a concept. It calls a retailer, verifies who answered, speaks "
             "their language, suggests what is due from purchase history, checks the mapped distributor's stock, "
             "reads the order back and only then confirms it into the distributor OMS. The seven steps along the "
             "bottom are the shape of every call; the next slides show how each is built.")


def s_architecture(deck, f, n, total):
    s = blank(deck)
    header(s, "Solution architecture", "The model holds the conversation; code makes every business decision")

    y, h = 1.55, 1.5
    blocks = [
        (0.6, 2.0, INK, WHITE, PALE, "Retailer", ["Phone or browser", "Push-to-talk", "Any of 10 languages"]),
        (3.05, 2.75, CARD, INK, SLATE, "Voice layer",
         ["Sarvam saaras:v4 speech-to-text", "Sarvam bulbul:v3 voices", "Fallback: browser speech, typing"]),
        (6.25, 3.0, GREEN, WHITE, GREEN_TINT, "Agent engine",
         ["Sarvam-105B LLM, function calling", f"{f['tools']} tools, run one at a time", "in a fixed priority order"]),
        (9.7, 3.03, CORAL_TINT, INK, SLATE, "6 safety gates",
         ["Do-Not-Call · identity before data", "Said-it-or-no-order · read-back hash", "Terminal locks · stock & credit"]),
    ]
    for x, w, fill, tc, sc, title, lines in blocks:
        card(s, x, y, w, h, fill, LINE if fill == CARD else None)
        text(s, x + 0.2, y + 0.15, w - 0.4, 0.4, title, 16, CORAL if title.startswith("6") else tc, True)
        text(s, x + 0.2, y + 0.55, w - 0.4, 0.9, lines, 12, sc if fill != CARD else SLATE, spacing=1)
    for x in (2.63, 5.83, 9.28):
        arrow(s, x, y + 0.6, 0.4, 0.3, MSO_SHAPE.LEFT_RIGHT_ARROW, SLATE)

    arrow(s, 11.0, 3.12, 0.4, 0.3, MSO_SHAPE.DOWN_ARROW, SLATE)
    card(s, 0.6, 3.5, 12.13, 1.5, GREEN_TINT)
    text(s, 0.85, 3.6, 11.6, 0.35, [[("Decision core", {"bold": True, "color": GREEN, "size": 15}),
                                    ("   deterministic Python, unit-tested; the LLM can only call it", {"color": SLATE})]],
         12)
    modules = [("Catalogue", "name, MRP, colour, pack"), ("Quantity", "vernacular numbers; boxes → ask"),
               ("Order state", "stock cap, hash, confirm"), ("Recommender", "due score, cross-sell"),
               ("Call planner", "priority, windows, DNC"), ("Escalation", "9 triggers, priorities")]
    mw, gap = 1.88, 0.08
    for i, (name, what) in enumerate(modules):
        x = 0.85 + i * (mw + gap)
        card(s, x, 4.02, mw, 0.82, WHITE, radius=0.12)
        text(s, x + 0.12, 4.07, mw - 0.24, 0.75, [[(name, {"bold": True, "size": 13})], [(what, {"color": SLATE})]],
             11.5, spacing=0, anchor=MSO_ANCHOR.MIDDLE)

    arrow(s, 6.54, 5.03, 0.26, 0.4, MSO_SHAPE.UP_DOWN_ARROW, SLATE)
    card(s, 0.6, 5.45, 12.13, 1.2, GOLD_TINT)
    text(s, 0.85, 5.55, 11.6, 0.35, [[("Data & integrations", {"bold": True, "color": RGBColor(0x9A, 0x62, 0x00),
                                                               "size": 15})]], 12)
    integrations = ["Retailer & product master", "Purchase history", "Distributor stock & credit",
                    "Distributor OMS (idempotent)", "WhatsApp slip · follow-ups"]
    iw = 2.27
    for i, name in enumerate(integrations):
        x = 0.85 + i * (iw + 0.06)
        c = card(s, x, 5.95, iw, 0.5, WHITE, radius=0.3)
        fill_frame(c.text_frame, name, 12, INK, True, PP_ALIGN.CENTER, MSO_ANCHOR.MIDDLE)
    footer(s, "Solution", n, total)
    notes(s, "Read it top to bottom. The retailer speaks; Sarvam turns speech into text and back. The LLM only "
             "decides what to say and which tool to call. Every tool goes through six safety gates and then into "
             "plain, tested Python: the catalogue resolver, quantity parser, order state, recommender, planner and "
             "escalation policy. So the model never computes a price, a stock level or a quantity, and it cannot "
             "invent an order. The bottom row is what the core reads from and writes to.")


def s_call_logic(deck, f, n, total):
    s = blank(deck)
    header(s, "Conversation and business logic", "Every call follows the retailer, while code enforces the rules")
    steps = [
        ("Plan", "Rank by due value × recency × segment × stock. Skip Do-Not-Call, credit hold, open complaints."),
        ("Greet & verify", "Name Marico and the distributor. No history is shared until the shop confirms identity."),
        ("Discover", "Due items from each SKU's stock cycle (score ≥ 0.8), sized to last until the next visit."),
        ("Build cart", "Match by name, MRP (\"105 wala\"), colour or pack. Boxes or \"thoda zyada\" → ask."),
        ("Recommend", "At most one cross-sell and one upsell, in stock, with a reason. A no is final."),
        ("Read back", "Code writes the summary the retailer hears and locks a hash of the cart."),
        ("Confirm", "A yes on a later turn → order to OMS + WhatsApp slip. Else callback or escalation."),
    ]
    w, gap = 1.62, 0.12
    for i, (name, rule) in enumerate(steps):
        x = 0.6 + i * (w + gap)
        card(s, x, 1.55, w, 2.75, GREEN_TINT if i in (5, 6) else CARD)
        badge(s, x + 0.15, 1.7, 0.42, str(i + 1), GREEN, size=13)
        text(s, x + 0.15, 2.22, w - 0.3, 0.4, name, 14, INK, True)
        text(s, x + 0.15, 2.6, w - 0.3, 1.65, rule, 11.5, SLATE, spacing=0)

    text(s, 0.6, 4.55, 12.1, 0.35, [[("The six surprise scenarios", {"bold": True, "size": 16}),
                                    ("   each is a tested code path and passes in the Scenario Lab", {"color": SLATE})]],
         13)
    cases = [
        ("Hindi → English", "Language is detected every turn; the cart and context carry over."),
        ("Out-of-stock SKU", "Checked against the mapped distributor; one in-stock alternative offered."),
        ("Complaint about last order", "Logged and escalated to a sales rep; no selling on that call."),
        ("Quantity changed midway", "The line is replaced, not added, and the order is read back again."),
        ("10 boxes, not 10 pieces", "The data has no box size, so the agent asks for pieces, never guesses."),
        ("Refuses, but call back", "A callback task with the time; no order and no pressure."),
    ]
    cw, ch = 3.97, 0.84
    for i, (title, how) in enumerate(cases):
        x = 0.6 + (i % 3) * (cw + 0.11)
        y = 5.0 + (i // 3) * (ch + 0.1)
        card(s, x, y, cw, ch, WHITE, LINE)
        text(s, x + 0.18, y + 0.08, cw - 0.36, ch - 0.12, [[(title, {"bold": True, "size": 13, "color": GREEN})],
                                                            [(how, {})]], 11.5, SLATE, spacing=1,
             anchor=MSO_ANCHOR.MIDDLE)
    footer(s, "Solution", n, total)
    notes(s, "The flow is natural: a retailer can verify and order in one sentence. What is rigid is enforced in "
             "code: no history before identity, no product or quantity nobody said, no confirmation before a "
             "read-back heard on an earlier turn. The recommender uses each SKU's stock cycle from purchase history; "
             "the planner ranks who to call. Bottom: the six live-test scenarios and how each is handled.")


def s_stack(deck, f, n, total):
    s = blank(deck)
    header(s, "Technology stack", "An Indic-first stack with a fallback at every layer")
    rows = [
        ("Speech-to-text", "Sarvam saaras:v4", "22 Indian languages and code-mix; 50 brand keyterms. Fallback: browser"),
        ("Text-to-speech", "Sarvam bulbul:v3", "11 languages, model routed per language. Assamese → Hindi or English"),
        ("Language model", "Sarvam-105B (conversations)", "Indic-native, function calling. Gemini Flash-Lite switchable"),
        ("Agent runtime", "Python 3.12 · FastAPI", f"{f['tools']} tools, priority executor, streamed turn events"),
        ("Decision core", "Pure Python modules", "Catalogue, quantity, order, recommender, planner, escalation"),
        ("Data & records", "pandas · SQLite", "Workbook loader with data-quality report; JSON records, CSV export"),
        ("Web console", "HTML / JS, no build step", "Push-to-talk, 30 pre-recorded fillers, live cart, decision log"),
        ("Testing", "pytest · Scenario Lab", "93 unit tests; 25 scenarios played by an AI shopkeeper"),
    ]
    widths = [1.75, 2.55, 3.75]
    shape = s.shapes.add_table(len(rows) + 1, 3, Inches(0.6), Inches(1.55), Inches(sum(widths)), Inches(5.2))
    table = shape.table
    for c, wd in enumerate(widths):
        table.columns[c].width = Inches(wd)
    for r, row in enumerate([("Layer", "Choice", "Why it fits · fallback")] + rows):
        table.rows[r].height = Inches(0.42 if r == 0 else 0.58)
        for c, value in enumerate(row):
            cell = table.cell(r, c)
            cell.fill.solid()
            cell.fill.fore_color.rgb = INK if r == 0 else (WHITE if r % 2 else CARD)
            cell.margin_left = cell.margin_right = Inches(0.1)
            cell.vertical_anchor = MSO_ANCHOR.MIDDLE
            fill_frame(cell.text_frame, value, 12 if r else 12, WHITE if r == 0 else (INK if c < 2 else SLATE),
                       bold=(r == 0 or c == 1), anchor=MSO_ANCHOR.MIDDLE, margin=0.05, spacing=0)

    data = CategoryChartData()
    data.categories = ["Speech-to-text", "Agent model (2 calls)", "Text-to-speech"]
    data.add_series("Seconds", (0.4, 1.5, 1.0))
    gf = s.shapes.add_chart(XL_CHART_TYPE.BAR_CLUSTERED, Inches(8.95), Inches(1.95), Inches(3.8), Inches(2.3), data)
    chart = gf.chart
    style_chart(chart, [SLATE, GREEN, SLATE], '0.0" s"')
    chart.category_axis.reverse_order = True
    text(s, 8.95, 1.55, 3.8, 0.4, "Measured time per turn (median)", 14, INK, True)

    for i, (big, small) in enumerate([("0 s", "a filler clip plays the moment a tool starts, so the line never "
                                                  "goes silent"),
                                      (f"{f['passed']}/{f['scenarios']}", "test scenarios passed in the last full "
                                                                         "live run")]):
        y = 4.55 + i * 1.12
        card(s, 8.95, y, 3.8, 1.0, GREEN_TINT if i == 0 else CARD)
        text(s, 9.1, y + 0.1, 1.15, 0.8, big, 26, GREEN, True, anchor=MSO_ANCHOR.MIDDLE)
        text(s, 10.25, y + 0.1, 2.35, 0.8, small, 12, SLATE, anchor=MSO_ANCHOR.MIDDLE, spacing=0)
    text(s, 8.95, 6.75, 3.8, 0.25, "Latency: prototype measurements, Dec 2026.", 10, SLATE)
    footer(s, "Solution", n, total)
    notes(s, "Each layer was picked for Indian retail: Sarvam's speech models handle code-mixed Hindi-English and "
             "regional languages, and the brand keyterms stop 'Saffola' or 'Livon' being misheard. Every layer has "
             "a fallback, so a vendor outage degrades the call instead of dropping it. The model is swappable: the "
             "same tools run on Gemini. Latency: about 0.4 s to transcribe, 1.5 s for the model across two calls, "
             "1 s to voice the reply; a filler clip covers the gap.")


def s_integrations(deck, f, n, total):
    s = blank(deck)
    header(s, "Key integrations", "From a phone call to a distributor-ready order")
    rows = [
        ("1", "Retailer, product & purchase data",
         "Today: workbook loaded with data-quality checks", "Next: Marico DMS / SFA master-data API"),
        ("2", "Distributor stock & credit",
         "Today: per-distributor stock, checked on every add and at confirm", "Next: live stock, credit & outstanding"),
        ("3", "Distributor order management",
         "Today: order pushed with an idempotency key, ACK returned", "Next: DMS order push + delivery status"),
        ("4", "WhatsApp order slip",
         "Today: itemised slip in the retailer's language, \"Reply 1 to modify\"", "Next: WhatsApp Business template"),
        ("5", "Follow-up queue",
         "Today: callbacks, complaints, escalations, Do-Not-Call, insights", "Next: tasks in the sales rep's SFA app"),
    ]
    for i, (num, title, today, nxt) in enumerate(rows):
        y = 1.55 + i * 1.02
        card(s, 0.6, y, 7.0, 0.92, CARD)
        badge(s, 0.78, y + 0.22, 0.48, num, GREEN, size=14)
        text(s, 1.45, y + 0.06, 6.0, 0.33, title, 14, INK, True)
        text(s, 1.45, y + 0.39, 6.0, 0.5, [[(today, {"color": SLATE})], [(nxt, {"color": GREEN, "bold": True})]],
             11, spacing=0)

    p, stock = f["p"], f["stock"]
    lines = [(p["P001"], 15, "retailer_request"), (p["P006"], 10, "cross_sell")]
    assert all(stock[("D001", pr.sku)] >= q for pr, q, _ in lines)
    total_value = sum(pr.price * q for pr, q, _ in lines)
    code = ['{',
            '  "order_id": "ORD-1515CF47",',
            '  "retailer_id": "R002",  "distributor_id": "D001",',
            '  "language": "hi-IN",',
            '  "lines": [']
    for i, (pr, q, src) in enumerate(lines):
        code += [f'    {{"sku_id": "{pr.sku}", "pack": "{pr.pack}",',
                 f'     "qty_units": {q}, "unit_price": {pr.price:.0f},',
                 f'     "line_value": {pr.price * q:.0f},',
                 f'     "source": "{src}"}}' + ("," if i == 0 else "")]
    code += ['  ],',
             f'  "total_value": {total_value:.0f},',
             '  "credit_check": "CLEAR",',
             '  "confirmation_status": "CONFIRMED",',
             '  "confirmation_utterance": "Haan, confirm kar do",',
             '  "oms_ack_id": "ACK-78C57F7A"',
             '}']
    text(s, 7.95, 1.55, 4.8, 0.35, "Structured order record sent to the OMS", 14, INK, True)
    c = card(s, 7.95, 1.95, 4.78, 4.45, INK, radius=0.04)
    fill_frame(c.text_frame, code, 10.5, PALE, font=MONO, spacing=0, margin=0.18, anchor=MSO_ANCHOR.MIDDLE)
    text(s, 7.95, 6.48, 4.78, 0.45, "Every line carries its source, so uplift from cross-sell and upsell is "
                                    "measurable per call.", 11, SLATE, spacing=0)
    footer(s, "Solution", n, total)
    notes(s, "Five integration points, each running in the prototype and each with a clear production equivalent. "
             "Stock and credit are checked both when an item is added and again at confirmation. The OMS push uses "
             "an idempotency key, so a retried request never creates a duplicate order. The record on the right is "
             "the real schema: retailer, mapped distributor, SKU lines priced at the distributor billing price, the "
             "retailer's exact confirmation words and the OMS acknowledgement.")


# ---------- scalability deck (3 slides) ----------

def sc_roadmap(deck, f, n, total):
    s = blank(deck)
    header(s, "Scalability approach", "Scale in stages, and move on only when a stage earns it")
    stages = [("Prototype", "built"), ("Pilot", "8 weeks"), ("Regional", "6 months"), ("National", "12 months +")]
    rows = [
        ("Reach", ["100 synthetic outlets, 10 distributors", "1 distributor, about 2,500 outlets",
                   "10-20 distributors, about 50,000 outlets", "All distributors, 5 lakh calls a day"]),
        ("Languages", ["10 in the data, 9 with a voice", "Hindi plus one South Indian language",
                       "All 10 dataset languages", "22 for listening; voices as Sarvam adds them"]),
        ("What we build", ["Agent, safety gates, Scenario Lab, console", "Telephony, live DMS for one distributor, "
                           "A/B test against human callers", "DMS adapters, campaign orchestrator, QA dashboards",
                           "Self-hosted speech, autoscaled media, SETU 2.0 dashboards"]),
        ("Gate to the next stage", ["25 test scenarios pass", "Conversion at or above human callers; order "
                                    "accuracy 99%+; complaints within limits", "Positive incremental sales per "
                                    "outlet; stable escalation rate", "Cost to serve and field time freed, "
                                    "tracked monthly"]),
    ]
    lx, lw, cw, gap = 0.6, 1.45, 2.57, 0.1
    xs = [lx + lw + gap + i * (cw + gap) for i in range(4)]
    for i, (name, when) in enumerate(stages):
        shape = MSO_SHAPE.PENTAGON if i == 0 else MSO_SHAPE.CHEVRON
        c = box(s, xs[i] - (0.14 if i else 0), 1.55, cw + (0.14 if i else 0), 0.66,
                SLATE if i == 0 else (GREEN if i < 3 else GOLD), None, shape)
        fill_frame(c.text_frame, [[(name, {"bold": True, "size": 15}), ("  " + when, {"size": 12})]], 14, WHITE,
                   align=PP_ALIGN.CENTER, anchor=MSO_ANCHOR.MIDDLE)
    y = 2.35
    for label, cells in rows:
        h = 0.78 if label in ("Reach", "Languages") else 1.08
        text(s, lx, y, lw, h, label, 13, GREEN, True, anchor=MSO_ANCHOR.MIDDLE)
        for i, value in enumerate(cells):
            card(s, xs[i], y, cw, h, CARD if i else GREEN_TINT, radius=0.1)
            text(s, xs[i] + 0.14, y, cw - 0.28, h, value, 12, INK if label != "Gate to the next stage" else SLATE,
                 anchor=MSO_ANCHOR.MIDDLE, spacing=0)
        y += h + 0.1
    text(s, 0.6, y + 0.05, 12.1, 0.3,
         "Reach and gate figures are proposed targets, to be agreed with Marico before the pilot. The same code base "
         "runs at every stage; what changes is telephony, integrations and capacity.", 11, SLATE, spacing=0)
    footer(s, "Scalability", n, total)
    notes(s, "Four stages, one code base. The pilot is deliberately small: one distributor, two languages and an "
             "A/B test against human telecallers, so we learn conversion, order accuracy and complaint rates before "
             "spending on scale. Each stage has a gate; we only expand when the numbers clear it. Languages grow "
             "with the distributor footprint: the speech model already listens in 22 Indian languages.")


def sc_sizing(deck, f, n, total):
    s = blank(deck)
    z, i = f["case"]["sizing"], f["case"]["impact"]
    header(s, "Scalability approach", f"5 lakh calls a day needs about {round(z['burst_concurrency'], -2):,} "
                                      "concurrent lines at peak")
    order = ["10:00-12:00", "12:00-14:00", "15:00-17:00", "17:00-19:00"]
    shares = {w: f["windows"].get(w, 0) / sum(f["windows"].values()) for w in order}
    calls, minutes = z["connected_calls_per_day"], 2.5
    conc = [round(calls * shares[w] * minutes / 120) for w in order]
    data = CategoryChartData()
    data.categories = [f"{w.replace(':00', '').replace('-', '–')}\n{shares[w]:.0%} of outlets" for w in order]
    data.add_series("Concurrent calls", conc)
    text(s, 0.6, 1.55, 7.2, 0.4, "Average concurrent calls in each preferred calling window", 14, INK, True)
    gf = s.shapes.add_chart(XL_CHART_TYPE.COLUMN_CLUSTERED, Inches(0.6), Inches(1.95), Inches(7.2), Inches(3.75), data)
    style_chart(gf.chart, [SLATE, SLATE, SLATE, GOLD], '#,##0')
    card(s, 0.6, 5.85, 7.2, 0.95, GOLD_TINT)
    text(s, 0.8, 5.9, 6.8, 0.85,
         [[("Peak shaving: ", {"bold": True}), ("40% of outlets prefer 17:00-19:00. The call planner books each outlet "
                                               "in the least-loaded half hour of its window and retries off-peak, "
                                               "which lowers the capacity we have to buy.", {})]], 12, INK,
         anchor=MSO_ANCHOR.MIDDLE, spacing=0)

    stats = [
        (f"{z['minutes_per_day'] / 1e5:.1f} lakh", "voice minutes a day (5 lakh connected calls × 2.5 min)"),
        (f"{z['dials_per_day'][0] / 1e5:.1f}-{z['dials_per_day'][1] / 1e5:.1f} lakh",
         f"dials a day at a 55-65% answer rate; ~{z['dials_per_second_peak']} a second at peak"),
        (f"{z['avg_peak_concurrency']:,} → {z['burst_concurrency']:,}", "concurrent calls at peak, average → 1.3× burst"),
    ]
    for k, (big, small) in enumerate(stats):
        y = 1.55 + k * 0.98
        card(s, 8.2, y, 4.53, 0.88, CARD)
        text(s, 8.38, y, 2.15, 0.88, big, 21, GREEN, True, anchor=MSO_ANCHOR.MIDDLE)
        text(s, 10.5, y, 2.1, 0.88, small, 11, SLATE, anchor=MSO_ANCHOR.MIDDLE, spacing=0)

    data = CategoryChartData()
    data.categories = ["AI agent", "Human telecaller"]
    data.add_series("₹ per connected call", (round(i["ai_cost_per_call"], 2), round(i["human_cost_per_call"], 2)))
    text(s, 8.2, 4.55, 4.53, 0.35, "Cost per connected call (₹, modelled)", 14, INK, True)
    gf = s.shapes.add_chart(XL_CHART_TYPE.BAR_CLUSTERED, Inches(8.2), Inches(4.9), Inches(4.53), Inches(1.35), data)
    style_chart(gf.chart, [GREEN, SLATE], '"₹"0.00')
    gf.chart.category_axis.reverse_order = True
    text(s, 8.2, 6.3, 4.53, 0.5, f"AI cost per order about ₹{i['ai_cost_per_order']:,.0f}, "
                                 f"{i['cost_pct_of_order_value']:.1f}% of order value. Assumptions are editable on "
                                 "the app's Business case page.", 10.5, SLATE, spacing=0)
    footer(s, "Scalability", n, total)
    notes(s, "The sizing uses the dataset's own calling-window preferences. At 5 lakh connected calls of 2.5 minutes, "
             "the 17:00-19:00 window alone needs about 4,170 concurrent calls, and about 5,400 with a 1.3x burst. "
             "Because answer rates are 55-65%, the dialer must place 7.7 to 9.1 lakh dials a day. Answering-machine "
             "and caller-tune detection runs before any speech or LLM spend. The planner already spreads calls "
             "within each window. Cost per call is modelled from editable assumptions, not vendor quotes.")


def sc_architecture(deck, f, n, total):
    s = blank(deck)
    header(s, "Scalability approach", "New regions, languages and distributors plug in as configuration")
    layers = [
        ("Campaign orchestrator", "Kafka / Pub/Sub · planner priority, local calling windows, retries, opt-outs"),
        ("Telephony", "SIP trunks from Indian carriers · declared numbers · answering-machine detection"),
        ("Media pipeline", "LiveKit or Pipecat on Kubernetes · streaming audio, barge-in, autoscaling"),
        ("Speech", "Streaming Indic STT / TTS · Sarvam API, self-hosted once volume justifies it"),
        ("Conversation", "LLM with context caching · tools only, no business decisions"),
        ("Decision services", "This prototype's core, stateless and horizontally scaled"),
        ("Integrations", "One DMS adapter per distributor system · OMS · WhatsApp · SFA / CRM"),
    ]
    lw, lh = 5.6, 0.62
    for k, (name, what) in enumerate(layers):
        y = 1.55 + k * (lh + 0.08)
        highlight = name == "Decision services"
        card(s, 0.6, y, lw, lh, GREEN if highlight else CARD, radius=0.15)
        text(s, 0.78, y, 1.9, lh, name, 12.5, WHITE if highlight else INK, True, anchor=MSO_ANCHOR.MIDDLE,
             spacing=0)
        text(s, 2.72, y, lw - 2.25, lh, what, 11, GREEN_TINT if highlight else SLATE, anchor=MSO_ANCHOR.MIDDLE,
             spacing=0)
    side = [("Data", "Redis live sessions\n\nPostgres orders\n\nWarehouse analytics", INK),
            ("Quality", "LLM judge on every call\n\nHuman sampling\n\nDashboards & alerts", CORAL)]
    for k, (name, what, color) in enumerate(side):
        x = 6.35 + k * 0.98
        c = card(s, x, 1.55, 0.88, 4.82, color, radius=0.12)
        text(s, x, 1.7, 0.88, 0.35, name, 12, WHITE, True, align=PP_ALIGN.CENTER)
        text(s, x + 0.06, 2.15, 0.76, 4.1, what, 10.5, WHITE, align=PP_ALIGN.CENTER, spacing=0)

    blocks = [
        ("Languages", "Listening already covers 22 Indian languages; voices, keyterms and fixed phrases are set per "
                      "language and reviewed by native speakers. Gap today: no Assamese voice, so the agent offers "
                      "Hindi or English."),
        ("Geographies & distributors", "Each distributor plugs in through an adapter for stock, credit and order "
                                       "push. Regional catalogues and local calling windows are data, not code."),
        ("Compliance & trust", "140-series numbers until counsel confirms otherwise, AI-voice campaigns declared to "
                               "the carrier, DPDP consent and recording disclosure, instant opt-out across numbers."),
    ]
    for k, (title, body) in enumerate(blocks):
        y = 1.55 + k * 1.64
        card(s, 8.4, y, 4.33, 1.52, GOLD_TINT if k == 2 else GREEN_TINT)
        text(s, 8.6, y + 0.1, 3.95, 0.35, title, 14, INK, True)
        text(s, 8.6, y + 0.45, 3.95, 1.05, body, 11, SLATE, spacing=0)
    text(s, 0.6, 6.5, 7.6, 0.4, "Highlighted layer is what the prototype already runs; the others replace the "
                                "browser and the mock integrations.", 11, SLATE, spacing=0)
    footer(s, "Scalability", n, total)
    notes(s, "Left is the production stack, bottom-up: integrations, the decision services we already have, the "
             "LLM, streaming speech, the media pipeline, telephony and a campaign orchestrator that runs the planner "
             "at scale. Data and quality run alongside every layer. Right: why adding a region is configuration. A "
             "new distributor is an adapter; a new language is a voice, keyterms and reviewed phrases. TRAI rules "
             "here come from secondary reporting and must be checked with counsel before a pilot.")


def build():
    f = facts()
    out = []
    for name, slides, label in [("Marico_Saathi_Solution.pptx",
                                 [s_cover, s_architecture, s_call_logic, s_stack, s_integrations], "Solution"),
                                ("Marico_Saathi_Scalability.pptx", [sc_roadmap, sc_sizing, sc_architecture],
                                 "Scalability")]:
        deck = new_deck()
        deck.core_properties.title = f"Marico Saathi: {label}"
        deck.core_properties.author = "Marico Saathi team"
        for k, make in enumerate(slides, 1):
            make(deck, f, k, len(slides))
        path = OUT_DIR / name
        deck.save(path)
        out.append(path)
    return out


if __name__ == "__main__":
    for p in build():
        print(p)
