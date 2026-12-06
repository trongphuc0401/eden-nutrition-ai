"""Two-page A4 report: page 1 = the recipe (profile, scores, ingredients, steps), page 2 = the personal analysis."""
from __future__ import annotations

import hashlib
import io
import logging
import math
import os
from concurrent.futures import ThreadPoolExecutor
from contextvars import ContextVar
from datetime import timedelta, timezone
from functools import lru_cache
from pathlib import Path
from typing import Any
from urllib.parse import urlparse

import httpx
from PIL import Image

from reportlab.lib.colors import HexColor
from reportlab.lib.pagesizes import A4
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.lib.utils import ImageReader
from reportlab.pdfgen.canvas import Canvas

from app.schemas.report_schema import NutritionReportDocument, PdfArtifact
from app.services.report_enrichment import structured_steps

# Fresh Citrus tokens, Citrus Grove palette (frontend/src/app/globals.css). Citrus is a fill only; text on it is STRONG.
BRAND = HexColor("#FF8A3D")
ACTION = HexColor("#16332B")
ORANGE_SOFT = HexColor("#FFF1E3")
PEACH = HexColor("#FFC49A")
CREAM = HexColor("#FFF7EA")
CARD = HexColor("#FFFFFF")
LINE = HexColor("#EEE6D6")
STRONG = HexColor("#16332B")
INK = HexColor("#1C2B26")
MUTED = HexColor("#55665F")
SUBTLE = HexColor("#7A8A83")
NEUTRAL_SOFT = HexColor("#F2F1EC")
GREEN = HexColor("#5C8F22")
LIME = HexColor("#C9E86A")
GREEN_TEXT = HexColor("#3F6212")
GREEN_SOFT = HexColor("#F4FAE1")
GREEN_LINE = HexColor("#DDEFA6")
YELLOW = HexColor("#FACC15")
YELLOW_TEXT = HexColor("#A16207")
YELLOW_SOFT = HexColor("#FFF8D6")
YELLOW_LINE = HexColor("#FDE68A")
CORAL_STRONG = HexColor("#E11D48")
CORAL_SOFT = HexColor("#FFF0F3")
CORAL_LINE = HexColor("#FECDD3")
WHITE = HexColor("#FFFFFF")

# Smoothie colour tone → page tint. Mirrors REPORT_TONES in frontend/src/features/workspace/report/report-tone.ts.
TONES: dict[str, dict[str, Any]] = {
    "orange": {"soft": HexColor("#FFF1E3"), "line": HexColor("#FFCFA8"), "accent": HexColor("#FF8A3D"), "text": HexColor("#9A3D0B")},
    "yellow": {"soft": HexColor("#FFF8D6"), "line": HexColor("#FADF7A"), "accent": HexColor("#FACC15"), "text": HexColor("#854D0E")},
    "red": {"soft": HexColor("#FFEEF1"), "line": HexColor("#FEBFCB"), "accent": HexColor("#F43F5E"), "text": HexColor("#9F1239")},
    "green": {"soft": HexColor("#F4FAE1"), "line": HexColor("#D3E99A"), "accent": HexColor("#8CC63F"), "text": HexColor("#3F6212")},
    "purple": {"soft": HexColor("#F6F0FF"), "line": HexColor("#DCC8FF"), "accent": HexColor("#A855F7"), "text": HexColor("#6B21A8")},
    "cream": {"soft": HexColor("#FBF5EA"), "line": HexColor("#E8DABF"), "accent": HexColor("#D6B98C"), "text": HexColor("#6B5233")},
}


# Headings follow the smoothie tone (dark shade of the page tint, ≥ 6:1 on it). Set per render; ContextVar keeps threads apart.
_TONE_TEXT: ContextVar[Any] = ContextVar("pdf_tone_text", default=STRONG)


def report_tone(doc: NutritionReportDocument) -> dict[str, Any]:
    group = doc.cover_color_group or next((item.color_group for item in doc.ingredients if item.color_group), None)
    return TONES.get((group or "orange").lower(), TONES["orange"])

logger = logging.getLogger(__name__)
PAGE_W, PAGE_H = A4
LEFT, RIGHT = 36.0, PAGE_W - 36.0
CONTENT_W = RIGHT - LEFT
BOTTOM = 62.0  # content stops above the disclaimer + footer
VIETNAM_TZ = timezone(timedelta(hours=7))
LOGO_PATH = Path(__file__).resolve().parents[1] / "assets" / "brand" / "eden-logo-horizontal.png"
FONTS_DIR = Path(__file__).resolve().parents[1] / "assets" / "fonts"
LOGO_RATIO = 900 / 372  # PNG size from the brand script (eden-logo-horizontal.svg viewBox 186 x 76, rendered 900 wide)
LOGO_H = 34.0


def _register_fonts() -> tuple[str, str]:
    # Every candidate must cover Vietnamese diacritics; Helvetica does not.
    candidates = []
    env_regular, env_bold = os.getenv("PDF_FONT_REGULAR"), os.getenv("PDF_FONT_BOLD")
    if env_regular and env_bold:
        candidates.append(("ReportBody", "ReportBody-Bold", Path(env_regular), Path(env_bold)))
    candidates += [
        ("SVN-Mont", "SVN-Mont-SemiBold", FONTS_DIR / "SVN-Mont-Regular.ttf", FONTS_DIR / "SVN-Mont-SemiBold.ttf"),
        ("Poppins", "Poppins-SemiBold", Path("C:/Windows/Fonts/Poppins-Regular.ttf"), Path("C:/Windows/Fonts/Poppins-SemiBold.ttf")),
        ("ArialVN", "ArialVN-Bold", Path("C:/Windows/Fonts/arial.ttf"), Path("C:/Windows/Fonts/arialbd.ttf")),
        ("NotoSans", "NotoSans-Bold", Path("/usr/share/fonts/truetype/noto/NotoSans-Regular.ttf"), Path("/usr/share/fonts/truetype/noto/NotoSans-Bold.ttf")),
        ("DejaVuSans", "DejaVuSans-Bold", Path("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"), Path("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf")),
    ]
    for regular_name, bold_name, regular_path, bold_path in candidates:
        if regular_path.exists() and bold_path.exists():
            pdfmetrics.registerFont(TTFont(regular_name, str(regular_path)))
            pdfmetrics.registerFont(TTFont(bold_name, str(bold_path)))
            return regular_name, bold_name
    logging.getLogger(__name__).warning("No Vietnamese-capable TTF found; PDF falls back to Helvetica.")
    return "Helvetica", "Helvetica-Bold"


BODY_FONT, BOLD_FONT = _register_fonts()

# ------------------------------------------------------------------ nutrient view-model (mirrors report-detail.ts)

NUTRIENTS: list[tuple[str, str, str, tuple[str, ...]]] = [
    ("calories", "Năng lượng", "kcal", ("năng lượng", "calories", "energy", "kcal")),
    ("carbohydrate", "Tinh bột", "g", ("carb", "tinh bột", "glucid")),
    ("protein", "Đạm", "g", ("protein", "đạm")),
    ("fat", "Chất béo", "g", ("chất béo", "fat", "lipid")),
    ("fiber", "Chất xơ", "g", ("xơ", "fiber")),
    ("sugar", "Đường", "g", ("đường", "sugar")),
    ("sodium", "Natri", "mg", ("natri", "sodium")),
]
SLIGHT_MARGIN = 0.2  # up to 20 % above the range still counts as "slightly high"

STATUS_STYLE = {
    "in": ("Vừa đủ", GREEN_TEXT, GREEN),
    "slightly_high": ("Hơi nhiều", YELLOW_TEXT, YELLOW),
    "high": ("Nhiều quá", CORAL_STRONG, CORAL_STRONG),
    "low": ("Còn ít", YELLOW_TEXT, YELLOW),
    "unknown": ("", SUBTLE, SUBTLE),
}

VERDICT_STYLE = {
    "good": (GREEN_SOFT, GREEN_LINE, GREEN_TEXT),
    "adjust": (YELLOW_SOFT, YELLOW_LINE, YELLOW_TEXT),
    "avoid": (CORAL_SOFT, CORAL_LINE, CORAL_STRONG),
}

SEASON_STYLE = {
    "in_season": ("Đang vào mùa", GREEN_SOFT, GREEN_TEXT),
    "year_round": ("Có quanh năm", GREEN_SOFT, GREEN_TEXT),
    "out_of_season": ("Trái vụ", YELLOW_SOFT, YELLOW_TEXT),
    "not_seasonal": ("Không theo mùa", NEUTRAL_SOFT, MUTED),
    "unknown": ("Chưa có lịch mùa", NEUTRAL_SOFT, MUTED),
}


def nutrient_key(label: str) -> str | None:
    lower = label.lower()
    for key, _label, _unit, aliases in NUTRIENTS:
        if lower == key or any(alias in lower for alias in aliases):
            return key
    return None


def range_status(value: float | None, minimum: float | None, maximum: float | None) -> str:
    if value is None or (minimum is None and maximum is None):
        return "unknown"
    if maximum is not None and value > maximum:
        return "slightly_high" if value <= maximum * (1 + SLIGHT_MARGIN) else "high"
    if minimum is not None and value < minimum:
        return "low"
    return "in"


def nutrient_rows(doc: NutritionReportDocument) -> list[dict[str, Any]]:
    """One row per nutrient: the personal / energy-share range wins, the research threshold fills the rest."""
    thresholds: dict[str, Any] = {}
    for rule in doc.thresholds:
        key = nutrient_key(rule.nutrient)
        if key and rule.unit != "%" and key not in thresholds:  # % of energy cannot sit on a gram axis
            thresholds[key] = rule
    ranges = {key: item for item in doc.reference_ranges if (key := nutrient_key(item.nutrient))}
    rows = []
    for key, label, unit, _aliases in NUTRIENTS:
        value = getattr(doc.totals, key)
        value = None if value is None else round(float(value), 1)
        reference, rule = ranges.get(key), thresholds.get(key)
        minimum = reference.minimum if reference and reference.minimum is not None else (rule.minimum if rule else None)
        maximum = reference.maximum if reference and reference.maximum is not None else (rule.maximum if rule else None)
        basis = reference.basis if reference else ("Mức khuyến nghị cho bữa phụ" if rule else None)
        rows.append({"key": key, "label": label, "unit": unit, "value": value, "min": minimum, "max": maximum,
                     "basis": basis, "status": range_status(value, minimum, maximum)})
    return rows


# ------------------------------------------------------------------ drawing helpers

def _fmt(value: float | None, digits: int = 1) -> str:
    if value is None:
        return "—"
    text = f"{value:.{digits}f}".rstrip("0").rstrip(".") if digits else f"{value:.0f}"
    return text.replace(".", ",")


def _short(value: Any, maximum: int) -> str:
    text = "—" if value in (None, "") else str(value)
    return text if len(text) <= maximum else text[: maximum - 1].rstrip() + "…"


def _fit(text: str, font: str, size: float, width: float) -> str:
    if pdfmetrics.stringWidth(text, font, size) <= width:
        return text
    while text and pdfmetrics.stringWidth(text + "…", font, size) > width:
        text = text[:-1]
    return text.rstrip() + "…"


def _wrap(text: str, font: str, size: float, width: float, max_lines: int = 3) -> list[str]:
    words = str(text).split()
    lines: list[str] = []
    current = ""
    for index, word in enumerate(words):
        trial = f"{current} {word}".strip()
        if pdfmetrics.stringWidth(trial, font, size) <= width:
            current = trial
            continue
        if current:
            lines.append(current)
        current = word
        if len(lines) == max_lines:
            lines[-1] = _fit(lines[-1] + " " + " ".join(words[index:]), font, size, width)
            return lines
    if current:
        lines.append(current)
    if len(lines) > max_lines:
        lines = lines[: max_lines - 1] + [_fit(" ".join(lines[max_lines - 1:]), font, size, width)]
    return lines


def _text(c: Canvas, text: str, x: float, y: float, width: float, *, font: str = BODY_FONT, size: float = 8,
          color=INK, leading: float | None = None, max_lines: int = 3) -> float:
    """Draws wrapped text from baseline y; returns the baseline after the last line."""
    leading = leading or size * 1.35
    c.setFont(font, size)
    c.setFillColor(color)
    for line in _wrap(text, font, size, width, max_lines):
        c.drawString(x, y, line)
        y -= leading
    return y


def _pill(c: Canvas, x: float, y: float, text: str, fill, color, *, size: float = 6.8, height: float = 13,
          stroke=None, right: bool = False) -> float:
    """Rounded badge whose bottom-left (or bottom-right when right=True) sits at x, y. Returns its width."""
    width = pdfmetrics.stringWidth(text, BOLD_FONT, size) + 12
    if right:
        x -= width
    c.setFillColor(fill)
    c.setStrokeColor(stroke or fill)
    c.roundRect(x, y, width, height, height / 2, fill=1, stroke=1 if stroke else 0)
    c.setFillColor(color)
    c.setFont(BOLD_FONT, size)
    c.drawString(x + 6, y + (height - size) / 2 + 1.2, text)
    return width


def _card(c: Canvas, x: float, top: float, width: float, height: float, *, fill=CARD, stroke=LINE, radius: float = 10) -> None:
    c.setFillColor(fill)
    c.setStrokeColor(stroke)
    c.setLineWidth(0.8)
    c.roundRect(x, top - height, width, height, radius, fill=1, stroke=1)


def _section(c: Canvas, title: str, y: float, note: str | None = None) -> float:
    c.setFillColor(_TONE_TEXT.get())
    c.setFont(BOLD_FONT, 10.5)
    c.drawString(LEFT, y, title)
    if note:
        c.setFont(BODY_FONT, 7.5)
        c.setFillColor(MUTED)
        c.drawRightString(RIGHT, y, note)
    return y - 14


def _header(c: Canvas, doc: NutritionReportDocument, page: int) -> None:
    tone = report_tone(doc)
    c.setFillColor(tone["soft"])
    c.rect(0, 0, PAGE_W, PAGE_H, fill=1, stroke=0)
    c.setFillColor(tone["accent"])
    c.rect(0, PAGE_H - 6, PAGE_W, 6, fill=1, stroke=0)
    text_x = LEFT
    if LOGO_PATH.exists():
        # Horizontal Eden Nutrition lockup (frontend: npm run brand). Its PNG keeps the SVG's padding, so offset slightly.
        c.drawImage(str(LOGO_PATH), LEFT - 3, PAGE_H - 66, width=LOGO_H * LOGO_RATIO, height=LOGO_H, mask="auto")
        text_x = LEFT + LOGO_H * LOGO_RATIO + 8
        c.setStrokeColor(LINE)
        c.setLineWidth(0.8)
        c.line(text_x - 2, PAGE_H - 60, text_x - 2, PAGE_H - 40)
        text_x += 8
    else:
        c.setFillColor(STRONG)
        c.setFont(BOLD_FONT, 12)
        c.drawString(LEFT, PAGE_H - 50, "EDEN NUTRITION")
        text_x = LEFT + pdfmetrics.stringWidth("EDEN NUTRITION", BOLD_FONT, 12) + 12
    c.setFillColor(STRONG)
    c.setFont(BOLD_FONT, 8.5)
    c.drawString(text_x, PAGE_H - 46, "Báo cáo sinh tố cá nhân hóa")
    c.setFont(BODY_FONT, 7)
    c.setFillColor(MUTED)
    c.drawString(text_x, PAGE_H - 57, "Sinh tố AI theo mùa")
    created = doc.created_at.astimezone(VIETNAM_TZ) if doc.created_at.tzinfo else doc.created_at.replace(tzinfo=timezone.utc).astimezone(VIETNAM_TZ)
    c.drawRightString(RIGHT, PAGE_H - 46, f"Ngày tạo: {created.strftime('%H:%M, %d/%m/%Y')}")
    c.drawRightString(RIGHT, PAGE_H - 57, f"Mã report: {doc.report_id}")


def _footer(c: Canvas, doc: NutritionReportDocument, page: int) -> None:
    c.setFont(BOLD_FONT, 6.5)
    c.setFillColor(ACTION)
    c.drawString(LEFT, 47, _short(doc.quality_label, 130))
    c.setFont(BODY_FONT, 6.5)
    c.setFillColor(MUTED)
    c.drawString(LEFT, 38, _short(doc.disclaimer, 140))
    c.setStrokeColor(LINE)
    c.setLineWidth(0.8)
    c.line(LEFT, 30, RIGHT, 30)
    c.setFont(BODY_FONT, 6.8)
    c.setFillColor(SUBTLE)
    c.drawString(LEFT, 19, "Eden Nutrition • Báo cáo dinh dưỡng có thể truy xuất nguồn")
    c.drawRightString(RIGHT, 19, f"Trang {page}/2")


# ------------------------------------------------------------------ step icons (24-unit grid, like the web icons)

def _step_icon(c: Canvas, kind: str, x: float, y: float, size: float = 14) -> None:
    """Line icon inside a size x size box whose bottom-left is x, y."""
    s = size / 24.0

    def P(px: float, py: float) -> tuple[float, float]:  # SVG coords (y down) -> PDF
        return x + px * s, y + (24 - py) * s

    c.saveState()
    c.setStrokeColor(ACTION)
    c.setLineWidth(1.3)
    c.setLineCap(1)
    c.setLineJoin(1)
    path = c.beginPath()

    def poly(*points: tuple[float, float], close: bool = False) -> None:
        path.moveTo(*P(*points[0]))
        for point in points[1:]:
            path.lineTo(*P(*point))
        if close:
            path.close()

    def circle(cx: float, cy: float, r: float) -> None:
        px, py = P(cx, cy)
        path.circle(px, py, r * s)

    if kind == "wash":  # droplet
        path.moveTo(*P(12, 3))
        path.curveTo(*P(8, 8), *P(5, 11), *P(5, 15))
        path.curveTo(*P(5, 19), *P(8, 22), *P(12, 22))
        path.curveTo(*P(16, 22), *P(19, 19), *P(19, 15))
        path.curveTo(*P(19, 11), *P(16, 8), *P(12, 3))
    elif kind in ("peel", "cut"):  # knife
        poly((4, 20), (15, 9))
        poly((14, 4), (20, 10), (16, 14), (10, 8), close=True)
    elif kind == "soak":  # waves
        for wy in (10, 16):
            path.moveTo(*P(3, wy))
            path.curveTo(*P(6, wy - 3), *P(9, wy - 3), *P(12, wy))
            path.curveTo(*P(15, wy + 3), *P(18, wy + 3), *P(21, wy))
    elif kind == "weigh":  # scale
        poly((12, 3), (12, 21))
        poly((5, 7), (19, 7))
        poly((8, 21), (16, 21))
        poly((5, 7), (2, 14), (8, 14), (5, 7))
        poly((19, 7), (16, 14), (22, 14), (19, 7))
    elif kind == "add":  # plus in square
        poly((4, 4), (20, 4), (20, 20), (4, 20), close=True)
        poly((12, 8), (12, 16))
        poly((8, 12), (16, 12))
    elif kind == "blend":  # blender jar
        poly((7, 3), (17, 3), (15.5, 14), (8.5, 14), close=True)
        poly((8, 14), (16, 14), (17, 21), (7, 21), close=True)
    elif kind == "rest":  # clock
        circle(12, 12, 9)
        poly((12, 7), (12, 12), (15.5, 14))
    elif kind == "pour":  # glass
        poly((6, 8), (18, 8), (16.5, 21), (7.5, 21), close=True)
        poly((10, 8), (11, 3), (15, 3))
    else:  # check
        poly((5, 12.5), (10, 17.5), (19, 7))
    c.drawPath(path, stroke=1, fill=0)
    c.restoreState()


# ------------------------------------------------------------------ page 1: recipe

def _bullets(c: Canvas, items: list[str], x: float, y: float, width: float, *, size: float = 7.4,
             leading: float = 9.6, max_lines: int = 2, color=INK, bottom: float = BOTTOM) -> tuple[float, int]:
    """Bulleted list; every item wraps (never cut mid-word). Returns (baseline after, items drawn)."""
    drawn = 0
    for item in items:
        lines = _wrap(item, BODY_FONT, size, width - 9, max_lines)
        if y - (len(lines) - 1) * leading < bottom:
            break
        c.setFillColor(color)
        c.circle(x + 2.2, y + size * 0.32, 1.5, fill=1, stroke=0)
        c.setFont(BODY_FONT, size)
        for line in lines:
            c.drawString(x + 9, y, line)
            y -= leading
        y -= 2
        drawn += 1
    return y, drawn


def _bullet_height(items: list[str], width: float, size: float = 7.4, leading: float = 9.6, max_lines: int = 2) -> float:
    return sum(len(_wrap(item, BODY_FONT, size, width - 9, max_lines)) * leading + 2 for item in items)


def _verdict_banner(c: Canvas, doc: NutritionReportDocument, top: float) -> float:
    """Answer first: can I drink this, why, and what exactly to change."""
    verdict = doc.verdict
    if not verdict:
        return top
    fill, stroke, color = VERDICT_STYLE.get(verdict.level, VERDICT_STYLE["adjust"])
    col_w = (CONTENT_W - 36) / 2
    has_tips = bool(verdict.suggestions)
    reason_w = col_w if has_tips else CONTENT_W - 24
    body = max(_bullet_height(verdict.reasons, reason_w), _bullet_height(verdict.suggestions, col_w) if has_tips else 0)
    height = 44 + body + (10 if has_tips else 0)
    _card(c, LEFT, top, CONTENT_W, height, fill=fill, stroke=stroke, radius=10)
    c.setFont(BODY_FONT, 7.5)
    c.setFillColor(MUTED)
    c.drawString(LEFT + 12, top - 15, "Kết luận cho bạn")
    c.setFont(BOLD_FONT, 13)
    c.setFillColor(color)
    c.drawString(LEFT + 12, top - 31, verdict.label)
    y = top - 46
    c.setFont(BOLD_FONT, 7.4)
    c.setFillColor(STRONG)
    if has_tips:
        c.drawString(LEFT + 12, y + 1, "Vì sao")
        c.drawString(LEFT + 24 + col_w, y + 1, "Nên làm")
        _bullets(c, verdict.reasons, LEFT + 12, y - 10, col_w, bottom=0)
        _bullets(c, verdict.suggestions, LEFT + 24 + col_w, y - 10, col_w, bottom=0)
    else:
        _bullets(c, verdict.reasons, LEFT + 12, y, reason_w, bottom=0)
    return top - height - 22


def _meta_line(doc: NutritionReportDocument) -> str:
    parts = []
    if doc.serving_ml:
        parts.append(f"≈ {doc.serving_ml} ml/ly")
    parts.append(f"{doc.servings} khẩu phần")
    if doc.meal_context:
        parts.append(doc.meal_context)
    parts.append(f"Mục tiêu: {doc.goal}")
    return " · ".join(parts)


def _profile_chips(c: Canvas, doc: NutritionReportDocument, y: float) -> float:
    profile = doc.profile_snapshot
    if not profile:
        return y
    chips: list[tuple[str, Any, Any]] = []
    if profile.gender:
        chips.append((f"{profile.gender}, {profile.age} tuổi" if profile.age else profile.gender, NEUTRAL_SOFT, STRONG))
    if profile.bmi:
        category = f" · {profile.bmi_category}" if profile.bmi_category else ""
        chips.append((f"BMI {_fmt(profile.bmi)}{category}", NEUTRAL_SOFT, STRONG))
    if profile.allergies:
        chips.append(("Dị ứng: " + ", ".join(profile.allergies[:4]), CORAL_SOFT, CORAL_STRONG))
    else:
        chips.append(("Không khai báo dị ứng", NEUTRAL_SOFT, MUTED))
    if profile.preferences:
        chips.append(("Thích: " + ", ".join(profile.preferences[:3]), CARD, ACTION))
    if profile.dislikes:
        chips.append(("Không thích: " + ", ".join(profile.dislikes[:3]), NEUTRAL_SOFT, MUTED))
    c.setFont(BODY_FONT, 7)
    c.setFillColor(MUTED)
    c.drawString(LEFT, y + 3.5, "Hồ sơ đầu vào")
    x = LEFT + 56
    for text, fill, color in chips:
        text = _fit(text, BOLD_FONT, 6.8, RIGHT - LEFT - 70)
        width = pdfmetrics.stringWidth(text, BOLD_FONT, 6.8) + 12
        if x + width > RIGHT:
            x, y = LEFT + 56, y - 17
        x += _pill(c, x, y, text, fill, color) + 5
    return y - 22


# Each score keeps its own colour on every smoothie tone (mirrors METRIC in report-summary.tsx). text ≥ 6:1 on white.
METRIC = {
    "fit": {"bar": HexColor("#FF8A3D"), "soft": HexColor("#FFF1E3"), "text": HexColor("#9A3D0B")},
    "season": {"bar": HexColor("#8CC63F"), "soft": HexColor("#F4FAE1"), "text": HexColor("#3F6212")},
    "safe": {"bar": HexColor("#38A3E0"), "soft": HexColor("#EAF5FC"), "text": HexColor("#0B5A85")},
    "conflict": {"bar": HexColor("#F43F5E"), "soft": HexColor("#FFF0F3"), "text": HexColor("#BE123C")},
}


def _score_tiles(c: Canvas, doc: NutritionReportDocument, top: float) -> float:
    scores, allergen = doc.scores, doc.allergen_check
    if not scores and not allergen:
        return top
    gap, height = 8.0, 84.0
    width = (CONTENT_W - 2 * gap) / 3
    tiles = []

    fit = scores.personal_fit if scores else None
    fit_lines = [f"{row.points:+d} {row.label}" for row in fit.breakdown[:3]] if fit and fit.breakdown else (
        ["Không có điểm nào bị trừ"] if fit else ["Chưa đủ dữ liệu"])
    tiles.append(("Mức phù hợp với bạn", str(fit.value) if fit else "—", "/100" if fit else "", METRIC["fit"], fit_lines))

    seasonal = scores.seasonal if scores else None
    month = (scores.season_month if scores else None) or doc.created_at.month
    seasonal_note = [f"Trái cây đúng mùa tháng {month} thì điểm cao"] if seasonal is not None else ["Chưa có lịch mùa cho nguyên liệu này"]
    tiles.append(("Điểm mùa vụ", str(seasonal) if seasonal is not None else "—", "/100" if seasonal is not None else "", METRIC["season"], seasonal_note))

    conflicts = allergen.conflicts if allergen else []
    if allergen and allergen.checked:
        allergen_note = [f"Đã đối chiếu: {', '.join(allergen.checked[:4])}"]
        allergen_note += [f"Trùng: {', '.join(conflicts[:3])}"] if conflicts else [f"{allergen.checked_ingredients} nguyên liệu không trùng"]
    else:
        allergen_note = ["Bạn chưa khai báo dị ứng"]
    tiles.append(("Dị ứng", str(len(conflicts)), " nguyên liệu trùng", METRIC["conflict"] if conflicts else METRIC["safe"], allergen_note))

    for index, (title, value, suffix, metric, notes) in enumerate(tiles):
        x = LEFT + index * (width + gap)
        _card(c, x, top, width, height, fill=CARD)
        c.saveState()  # coloured top edge, clipped to the card's rounded corners
        clip = c.beginPath()
        clip.roundRect(x, top - height, width, height, 10)
        c.clipPath(clip, stroke=0, fill=0)
        c.setFillColor(metric["bar"])
        c.rect(x, top - 3.5, width, 3.5, fill=1, stroke=0)
        c.restoreState()
        c.setFillColor(metric["soft"])
        c.roundRect(x + 10, top - 20, 9, 9, 2.5, fill=1, stroke=0)
        c.setFillColor(metric["bar"])
        c.circle(x + 14.5, top - 15.5, 2, fill=1, stroke=0)
        c.setFont(BOLD_FONT, 7.5)
        c.setFillColor(metric["text"])
        c.drawString(x + 24, top - 18, title)
        c.setFont(BOLD_FONT, 22)
        c.setFillColor(metric["text"])
        c.drawString(x + 10, top - 40, value)
        c.setFont(BODY_FONT, 8)
        c.setFillColor(MUTED)
        c.drawString(x + 12 + pdfmetrics.stringWidth(value, BOLD_FONT, 22), top - 40, suffix)
        ny = top - 53
        for note in notes:
            lines = _wrap(note, BODY_FONT, 6.5, width - 20, 2)
            if ny - (len(lines) - 1) * 8 < top - height + 5:
                break
            ny = _text(c, note, x + 10, ny, width - 20, size=6.5, color=MUTED, leading=8, max_lines=2)
    return top - height - 16


def _ingredient_table(c: Canvas, doc: NutritionReportDocument, y: float) -> float:
    per_serving = doc.servings > 1
    y = _section(c, "Nguyên liệu & mùa vụ", y, "Định lượng cho cả mẻ" if per_serving else "Định lượng cho 1 ly")
    kcal_by = {row.ingredient_id: row.nutrition.calories for row in doc.ingredient_nutrition}
    kcal_by.update({row.name: row.nutrition.calories for row in doc.ingredient_nutrition})
    cols = {"name": LEFT + 8, "amount": LEFT + 250, "kcal": LEFT + 305, "season": LEFT + 322}
    c.setFillColor(CARD)
    c.roundRect(LEFT, y - 6, CONTENT_W, 17, 6, fill=1, stroke=0)
    c.setFont(BOLD_FONT, 7)
    c.setFillColor(ACTION)
    c.drawString(cols["name"], y, "Nguyên liệu")
    c.drawRightString(cols["amount"], y, "Định lượng")
    c.drawRightString(cols["kcal"], y, "kcal/ly")
    c.drawString(cols["season"], y, "Mùa vụ & ghi chú")
    y -= 22
    tone = report_tone(doc)
    urls = list(dict.fromkeys(item.image_url for item in doc.ingredients[:8] if item.image_url))
    with ThreadPoolExecutor(max_workers=4) as pool:
        icons = dict(zip(urls, pool.map(_load_photo, urls)))
    for ingredient in doc.ingredients[:8]:
        kcal = kcal_by.get(ingredient.ingredient_id, kcal_by.get(ingredient.name))
        _ingredient_icon(c, ingredient.name, icons.get(ingredient.image_url or ""), cols["name"] + ICON_D / 2, y + 2.5, tone)
        c.setFont(BOLD_FONT, 8)
        c.setFillColor(STRONG)
        c.drawString(cols["name"] + ICON_D + 6, y, _fit(ingredient.name, BOLD_FONT, 8, 175 - ICON_D - 6))
        c.setFont(BODY_FONT, 8)
        c.setFillColor(INK)
        c.drawRightString(cols["amount"], y, f"{_fmt(ingredient.amount)} {ingredient.unit}")
        c.drawRightString(cols["kcal"], y, _fmt(kcal, 0))
        status = ingredient.season.status if ingredient.season else "unknown"
        label, fill, color = SEASON_STYLE.get(status, SEASON_STYLE["unknown"])
        x = cols["season"] + _pill(c, cols["season"], y - 3.5, label, fill, color, size=6.4, height=12) + 4
        if ingredient.substitution_for:
            _pill(c, x, y - 3.5, f"Thay {ingredient.substitution_for}", CARD, ACTION, size=6.4, height=12)
        c.setStrokeColor(LINE)
        c.setLineWidth(0.6)
        c.line(LEFT, y - 9.5, RIGHT, y - 9.5)
        y -= 22
    c.setFont(BOLD_FONT, 7.5)
    c.setFillColor(MUTED)
    c.drawString(cols["name"], y, "Tổng 1 ly")
    c.setFillColor(STRONG)
    c.drawRightString(cols["kcal"], y, _fmt(doc.totals.calories, 0))
    return y - 22


def _prep_steps(c: Canvas, doc: NutritionReportDocument, y: float) -> float:
    steps = doc.steps or [type("Step", (), step)() for step in structured_steps(doc.preparation_steps)]
    if not steps:
        return y
    note = f"Tổng khoảng {doc.prep_minutes} phút" if doc.prep_minutes else None
    y = _section(c, "Quá trình thực hiện", y, note) + 4
    columns, gap, height = 3, 8.0, 62.0
    width = (CONTENT_W - (columns - 1) * gap) / columns
    for index, step in enumerate(steps[:6]):
        row, col = divmod(index, columns)
        x, top = LEFT + col * (width + gap), y - row * (height + gap)
        _card(c, x, top, width, height, radius=8)
        c.setFillColor(report_tone(doc)["soft"])
        c.roundRect(x + 8, top - 30, 22, 22, 6, fill=1, stroke=0)
        _step_icon(c, step.kind, x + 12, top - 26)
        _pill(c, x + 4, top - 12, f"B{index + 1}", ACTION, WHITE, size=5.8, height=9)
        minutes = step.minutes
        timing = ("" if minutes is None else f" · {round(minutes * 60)} giây" if minutes < 1 else f" · {_fmt(minutes)} phút")
        c.setFont(BOLD_FONT, 7.8)
        c.setFillColor(STRONG)
        c.drawString(x + 36, top - 16, _fit(step.title, BOLD_FONT, 7.8, width - 44))
        if timing:
            c.setFont(BODY_FONT, 6.8)
            c.setFillColor(MUTED)
            c.drawString(x + 36, top - 26, timing.strip(" ·"))
        _text(c, step.detail, x + 8, top - 40, width - 16, size=6.6, color=MUTED, leading=8, max_lines=3)
    rows = math.ceil(min(len(steps), 6) / columns)
    return y - rows * (height + gap) - 10


def _usage_and_safety(c: Canvas, doc: NutritionReportDocument, y: float) -> None:
    y = _section(c, "Cách dùng & lưu ý", y)
    y = _text(c, doc.usage, LEFT, y, CONTENT_W, size=7.6, leading=10, max_lines=2)
    if doc.substitutions:
        y = _text(c, doc.substitutions, LEFT, y, CONTENT_W, size=7.2, color=MUTED, leading=9.5, max_lines=2)
    items = list(doc.warnings) or ([doc.warning] if doc.warning else [])
    if not items:
        items = ["Không phát hiện nguyên liệu trùng với dị ứng bạn đã khai báo."]
    review = doc.verdict.level != "good" if doc.verdict else doc.decision != "pass"
    fill, stroke, color = (YELLOW_SOFT, YELLOW_LINE, YELLOW_TEXT) if review else (GREEN_SOFT, GREEN_LINE, GREEN_TEXT)
    top = y - 4
    room = top - BOTTOM
    if room < 34:
        return
    width = CONTENT_W - 24
    needed = 26 + _bullet_height(items, width, size=7, leading=9)
    height = min(room, needed)
    _card(c, LEFT, top, CONTENT_W, height, fill=fill, stroke=stroke, radius=8)
    c.setFont(BOLD_FONT, 8)
    c.setFillColor(color)
    c.drawString(LEFT + 12, top - 13, "Lưu ý trước khi dùng")
    _, drawn = _bullets(c, items, LEFT + 12, top - 25, width, size=7, leading=9, color=INK, bottom=top - height + 6)
    if drawn < len(items):
        c.setFont(BODY_FONT, 6.6)
        c.setFillColor(MUTED)
        c.drawRightString(RIGHT - 12, top - height + 6, f"+{len(items) - drawn} lưu ý khác xem trong ứng dụng")


# ------------------------------------------------------------------ ingredient photos (same pictures as the web cover)

PHOTO_MAX_BYTES = 4 * 1024 * 1024
PHOTO_TIMEOUT = 6.0
PHOTO_D, PHOTO_OVERLAP, PHOTO_MAX = 50.0, 12.0, 4


def _photo_host_allowed(url: str) -> bool:
    """Only fetch from the image hosts the ingredient catalogue uses (Wikimedia, our Supabase storage)."""
    parsed = urlparse(url)
    if parsed.scheme != "https" or not parsed.hostname:
        return False
    host = parsed.hostname.lower()
    allowed = {"wikimedia.org"}
    supabase = urlparse(os.getenv("SUPABASE_URL", "")).hostname
    if supabase:
        allowed.add(supabase.lower())
    return any(host == item or host.endswith("." + item) for item in allowed)


@lru_cache(maxsize=256)
def _load_photo(url: str) -> ImageReader | None:
    """Download, centre-crop to a square and shrink. Any failure just means no photo for that ingredient."""
    if not _photo_host_allowed(url):
        return None
    try:
        with httpx.stream("GET", url, timeout=PHOTO_TIMEOUT, follow_redirects=True,
                          headers={"User-Agent": "EdenNutritionReport/1.0 (PDF report renderer)"}) as response:
            response.raise_for_status()
            if not response.headers.get("content-type", "").startswith("image/"):
                return None
            data = b""
            for chunk in response.iter_bytes():
                data += chunk
                if len(data) > PHOTO_MAX_BYTES:
                    return None
        image = Image.open(io.BytesIO(data))
        image.thumbnail((1200, 1200))
        image = image.convert("RGB")
        side = min(image.size)
        left, top = (image.width - side) // 2, (image.height - side) // 2
        image = image.crop((left, top, left + side, top + side)).resize((240, 240), Image.LANCZOS)
        buffer = io.BytesIO()
        image.save(buffer, format="JPEG", quality=85)
        buffer.seek(0)
        return ImageReader(buffer)
    except Exception as exc:  # network, HTTP or decoding errors
        logger.info("PDF ingredient photo skipped (%s): %s", url, exc)
        return None


def _ingredient_photos(doc: NutritionReportDocument) -> list[ImageReader]:
    urls = list(dict.fromkeys(item.image_url for item in doc.ingredients if item.image_url))[: PHOTO_MAX + 2]
    if not urls:
        return []
    with ThreadPoolExecutor(max_workers=4) as pool:
        photos = list(pool.map(_load_photo, urls))
    return [photo for photo in photos if photo is not None][:PHOTO_MAX]


def _photo_row_width(count: int) -> float:
    return PHOTO_D + (count - 1) * (PHOTO_D - PHOTO_OVERLAP) if count else 0.0


def _draw_photo_row(c: Canvas, photos: list[ImageReader], right: float, top: float, ring) -> None:
    x = right - _photo_row_width(len(photos))
    r = PHOTO_D / 2
    for photo in photos:
        cx, cy = x + r, top - r
        c.saveState()
        path = c.beginPath()
        path.circle(cx, cy, r)
        c.clipPath(path, stroke=0, fill=0)
        c.drawImage(photo, x, top - PHOTO_D, width=PHOTO_D, height=PHOTO_D)
        c.restoreState()
        c.setStrokeColor(WHITE)
        c.setLineWidth(2.2)
        c.circle(cx, cy, r, stroke=1, fill=0)
        c.setStrokeColor(ring)
        c.setLineWidth(0.6)
        c.circle(cx, cy, r + 1.4, stroke=1, fill=0)
        x += PHOTO_D - PHOTO_OVERLAP


ICON_D = 17.0


def _ingredient_icon(c: Canvas, name: str, photo: ImageReader | None, cx: float, cy: float, tone: dict[str, Any]) -> None:
    """Round photo of the ingredient, or its initial on the tone tint when there is no usable photo."""
    r = ICON_D / 2
    if photo is not None:
        c.saveState()
        path = c.beginPath()
        path.circle(cx, cy, r)
        c.clipPath(path, stroke=0, fill=0)
        c.drawImage(photo, cx - r, cy - r, width=ICON_D, height=ICON_D)
        c.restoreState()
    else:
        c.setFillColor(tone["soft"])
        c.circle(cx, cy, r, stroke=0, fill=1)
        c.setFillColor(tone["text"])
        c.setFont(BOLD_FONT, 8)
        c.drawCentredString(cx, cy - 2.8, (name.strip()[:1] or "?").upper())
    c.setStrokeColor(tone["line"])
    c.setLineWidth(0.7)
    c.circle(cx, cy, r, stroke=1, fill=0)


def _page_one(c: Canvas, doc: NutritionReportDocument) -> None:
    _header(c, doc, 1)
    photos = _ingredient_photos(doc)
    title_w = CONTENT_W - (_photo_row_width(len(photos)) + 14 if photos else 0)
    if photos:
        _draw_photo_row(c, photos, RIGHT, PAGE_H - 78, report_tone(doc)["line"])
    y = PAGE_H - 96
    c.setFillColor(_TONE_TEXT.get())
    c.setFont(BOLD_FONT, 20)
    for line in _wrap(doc.title, BOLD_FONT, 20, title_w, 2):
        c.drawString(LEFT, y, line)
        y -= 24
    y = _text(c, _meta_line(doc), LEFT, y + 4, title_w, size=8, color=MUTED, max_lines=2) - 10
    if photos:
        y = min(y, PAGE_H - 78 - PHOTO_D - 12)
    x = LEFT
    if not doc.verdict:  # reports made before verdicts existed
        passed = doc.decision == "pass"
        x += _pill(c, x, y, "Đã đạt kiểm tra" if passed else "Cần xem xét", GREEN_SOFT if passed else YELLOW_SOFT,
                   GREEN_TEXT if passed else YELLOW_TEXT) + 5
    month = (doc.scores.season_month if doc.scores else None) or doc.created_at.month
    if any(item.season and item.season.status == "in_season" for item in doc.ingredients):
        x += _pill(c, x, y, f"Đang vào mùa: Tháng {month}", GREEN_SOFT, GREEN_TEXT) + 5
    if doc.prep_minutes:
        _pill(c, x, y, f"Chuẩn bị ~{doc.prep_minutes} phút", CARD, ACTION)
    y -= 10 if x == LEFT and not doc.prep_minutes else 22
    y = _verdict_banner(c, doc, y + 6)
    y = _profile_chips(c, doc, y)
    if not doc.verdict:
        y = _score_tiles(c, doc, y)
    y = _ingredient_table(c, doc, y)
    y = _prep_steps(c, doc, y)
    _usage_and_safety(c, doc, y)
    _footer(c, doc, 1)


# ------------------------------------------------------------------ page 2: personal analysis

def _axis_max(row: dict[str, Any]) -> float:
    reference = row["max"] if row["max"] is not None else (row["min"] * 2 if row["min"] is not None else 0)
    return max(row["value"] or 0, reference, row["min"] or 0) * 1.25 or 1.0


def _range_bars(c: Canvas, rows: list[dict[str, Any]], x: float, top: float, width: float) -> float:
    c.setFont(BOLD_FONT, 9.5)
    c.setFillColor(STRONG)
    c.drawString(x, top, "Trong 1 ly có gì?")
    # legend
    lx = x + width
    c.setFont(BODY_FONT, 6.5)
    c.setFillColor(MUTED)
    lx -= pdfmetrics.stringWidth("Ly này", BODY_FONT, 6.5)
    c.drawString(lx, top, "Ly này")
    c.setFillColor(STRONG)
    c.circle(lx - 6, top + 2.3, 2.6, fill=1, stroke=0)
    lx -= 16 + pdfmetrics.stringWidth("Mức nên có", BODY_FONT, 6.5)
    c.setFillColor(MUTED)
    c.drawString(lx, top, "Mức nên có")
    c.setFillColor(GREEN_SOFT)
    c.setStrokeColor(GREEN_LINE)
    c.roundRect(lx - 18, top, 14, 5, 2.5, fill=1, stroke=1)

    y = top - 20
    label_w, value_w = 70.0, 70.0
    bar_x, bar_w = x + label_w, width - label_w - value_w - 8
    for row in rows:
        style_label, style_text, style_dot = STATUS_STYLE[row["status"]]
        c.setFont(BOLD_FONT, 7.6)
        c.setFillColor(STRONG)
        c.drawString(x, y, row["label"])
        end = _axis_max(row)
        c.setFillColor(NEUTRAL_SOFT)
        c.roundRect(bar_x, y - 1, bar_w, 7, 3.5, fill=1, stroke=0)
        if row["min"] is not None or row["max"] is not None:
            lo = (row["min"] or 0) / end * bar_w
            hi = (row["max"] if row["max"] is not None else end) / end * bar_w
            c.setFillColor(GREEN_SOFT)
            c.setStrokeColor(GREEN_LINE)
            c.setLineWidth(0.7)
            c.roundRect(bar_x + lo, y - 1, max(hi - lo, 2), 7, 3.5, fill=1, stroke=1)
        if row["value"] is not None:
            dot = min(row["value"] / end, 1) * bar_w
            c.setFillColor(WHITE)
            c.circle(bar_x + dot, y + 2.5, 4.6, fill=1, stroke=0)
            c.setFillColor(style_dot)
            c.circle(bar_x + dot, y + 2.5, 3.4, fill=1, stroke=0)
        if row["min"] is not None and row["max"] is not None:
            reference = f"Nên có {_fmt(row['min'])}–{_fmt(row['max'])} {row['unit']}"
        elif row["min"] is not None:
            reference = f"Nên có ít nhất {_fmt(row['min'])} {row['unit']}"
        elif row["max"] is not None:
            reference = f"Nên dưới {_fmt(row['max'])} {row['unit']}"
        else:
            reference = "Chưa có mức so sánh"
        if row["basis"]:
            reference += f" · {row['basis']}"
        c.setFont(BODY_FONT, 6.4)
        c.setFillColor(MUTED)
        c.drawString(bar_x, y - 9.5, _fit(reference, BODY_FONT, 6.4, bar_w + 4))
        c.setFont(BOLD_FONT, 8)
        c.setFillColor(STRONG)
        c.drawRightString(x + width, y, "Chưa đủ dữ liệu" if row["value"] is None else f"{_fmt(row['value'])} {row['unit']}")
        if row["value"] is not None and row["status"] != "unknown":
            c.setFont(BOLD_FONT, 6.4)
            c.setFillColor(style_text)
            c.drawRightString(x + width, y - 9, style_label)
        c.setStrokeColor(LINE)
        c.setLineWidth(0.5)
        c.line(x, y - 14, x + width, y - 14)
        y -= 26
    return y


def _season_calendar(c: Canvas, doc: NutritionReportDocument, y: float) -> float:
    rows = [item for item in doc.ingredients if item.season and item.season.months]
    if not rows:
        return y
    month = (doc.scores.season_month if doc.scores else None) or doc.created_at.month
    y = _section(c, "Lịch mùa vụ nguyên liệu tươi", y, f"Tháng hiện tại: {month}")
    name_w = 112.0
    cell = (CONTENT_W - name_w) / 12
    current_x = LEFT + name_w + (month - 1) * cell
    height = 14 + len(rows) * 15
    c.setFillColor(CARD)
    c.roundRect(current_x + 2, y - height + 8, cell - 4, height, 5, fill=1, stroke=0)
    c.setFont(BOLD_FONT, 6.6)
    for index in range(12):
        c.setFillColor(ACTION if index + 1 == month else SUBTLE)
        c.drawCentredString(LEFT + name_w + (index + 0.5) * cell, y, f"T{index + 1}")
    y -= 14
    for item in rows:
        c.setFont(BOLD_FONT, 7.4)
        c.setFillColor(STRONG)
        c.drawString(LEFT, y, _fit(item.name, BOLD_FONT, 7.4, name_w - 6))
        for index in range(12):
            px = LEFT + name_w + index * cell + (cell - 18) / 2
            if index + 1 in item.season.months:
                c.setFillColor(GREEN)
                c.roundRect(px, y - 1, 18, 8, 4, fill=1, stroke=0)
            else:
                c.setStrokeColor(SUBTLE)
                c.setLineWidth(0.5)
                c.setDash(1.5, 1.5)
                c.roundRect(px, y - 1, 18, 8, 4, fill=0, stroke=1)
                c.setDash()
        y -= 15
    c.setFont(BODY_FONT, 6.4)
    c.setFillColor(MUTED)
    c.setFillColor(GREEN)
    c.roundRect(LEFT, y - 1, 14, 6, 3, fill=1, stroke=0)
    c.setFillColor(MUTED)
    c.drawString(LEFT + 18, y, "Chính vụ")
    c.setStrokeColor(SUBTLE)
    c.setDash(1.5, 1.5)
    c.roundRect(LEFT + 60, y - 1, 14, 6, 3, fill=0, stroke=1)
    c.setDash()
    c.drawString(LEFT + 78, y, "Ngoài vụ (theo bảng mùa vụ; nguyên liệu không theo mùa không hiển thị)")
    return y - 20


def _threshold_checks(c: Canvas, doc: NutritionReportDocument, y: float) -> float:
    # the bars already show every nutrient; only list research rules that did not pass
    rules = [rule for rule in doc.thresholds if rule.status != "pass"] if doc.verdict else doc.thresholds
    if not rules:
        return y
    y = _section(c, "Điểm chưa đạt theo khuyến nghị", y)
    for rule in rules[:6]:
        if y < BOTTOM + 70:
            break
        color = GREEN_TEXT if rule.status == "pass" else (YELLOW_TEXT if rule.status == "review" else SUBTLE)
        c.setFillColor(color)
        c.circle(LEFT + 3, y + 2.4, 2.6, fill=1, stroke=0)
        value = "Chưa đủ dữ liệu" if rule.value is None else f"{_fmt(rule.value)} {rule.unit}"
        c.setFont(BOLD_FONT, 7.4)
        c.setFillColor(STRONG)
        c.drawString(LEFT + 10, y, _fit(f"{rule.nutrient}: {value}", BOLD_FONT, 7.4, 200))
        c.setFont(BODY_FONT, 7)
        c.setFillColor(color)
        c.drawString(LEFT + 215, y, _fit(rule.message, BODY_FONT, 7, CONTENT_W - 215))
        y -= 12
    return y - 10


def _trust(c: Canvas, doc: NutritionReportDocument, y: float) -> None:
    if y < BOTTOM + 40:
        return
    y = _section(c, "Số liệu trong báo cáo lấy từ đâu?", y)
    coverage = round(doc.data_coverage * 100)
    c.setFont(BODY_FONT, 7.4)
    c.setFillColor(MUTED)
    c.drawString(LEFT, y, "Số liệu đã có")
    c.setFillColor(NEUTRAL_SOFT)
    c.roundRect(LEFT + 64, y, 180, 5, 2.5, fill=1, stroke=0)
    c.setFillColor(GREEN)
    c.roundRect(LEFT + 64, y, max(180 * doc.data_coverage, 5), 5, 2.5, fill=1, stroke=0)
    c.setFont(BOLD_FONT, 7.4)
    c.setFillColor(STRONG)
    c.drawString(LEFT + 250, y, f"{coverage}%")
    y -= 11
    if coverage >= 100:
        explain = "Mọi nguyên liệu đều có đủ số liệu dinh dưỡng, nên các con số ở trên được tính đầy đủ."
    else:
        explain = (f"Đã tìm được số liệu cho {coverage}% các chất cần tính của nguyên liệu. Phần còn thiếu chưa được "
                   "cộng vào tổng, nên con số thực tế có thể cao hơn một chút.")
    y = _text(c, explain, LEFT, y, CONTENT_W, size=7, color=MUTED, leading=9, max_lines=2) - 3
    blocks = [
        ("Đã tự điều chỉnh", doc.data_checks, CORAL_STRONG),
        ("Còn thiếu", doc.missing_data, YELLOW_TEXT),
        ("Cách tính", doc.assumptions, MUTED),
        ("Nguồn", doc.sources, MUTED),
    ]
    for title, items, color in blocks:
        if not items:
            continue
        if y < BOTTOM + 4:
            break
        c.setFont(BOLD_FONT, 7.2)
        c.setFillColor(color)
        c.drawString(LEFT, y, title + ":")
        offset = pdfmetrics.stringWidth(title + ": ", BOLD_FONT, 7.2)
        lines = max(1, min(3, int((y - BOTTOM) // 9)))
        y = _text(c, "; ".join(items), LEFT + offset, y, CONTENT_W - offset, size=7, color=INK, leading=9, max_lines=lines) - 3


def _page_two(c: Canvas, doc: NutritionReportDocument) -> None:
    _header(c, doc, 2)
    y = PAGE_H - 96
    c.setFont(BOLD_FONT, 18)
    c.setFillColor(_TONE_TEXT.get())
    c.drawString(LEFT, y, "Phân tích cho riêng bạn")
    y = _text(c, doc.summary, LEFT, y - 17, CONTENT_W, size=7.8, color=MUTED, leading=10.4, max_lines=5) - 8
    if doc.verdict:
        y = _score_tiles(c, doc, y + 4) + 4
    rows = nutrient_rows(doc)
    height = 30 + len(rows) * 26
    _card(c, LEFT, y + 4, CONTENT_W, height, radius=10)
    _range_bars(c, rows, LEFT + 12, y - 12, CONTENT_W - 24)
    y -= height + 14
    y = _season_calendar(c, doc, y)
    y = _threshold_checks(c, doc, y)
    _trust(c, doc, y)
    _footer(c, doc, 2)


def render_report_pdf(document: NutritionReportDocument, output_path: Path) -> PdfArtifact:
    output_path.parent.mkdir(parents=True, exist_ok=True)
    canvas = Canvas(str(output_path), pagesize=A4, pageCompression=1)
    canvas.setTitle(document.title)
    canvas.setAuthor("Eden Nutrition")
    canvas.setSubject(f"Báo cáo dinh dưỡng {document.report_id}")
    canvas.setKeywords("sinh tố, dinh dưỡng, trái cây Việt, Eden Nutrition")
    token = _TONE_TEXT.set(report_tone(document)["text"])
    try:
        _page_one(canvas, document)
        canvas.showPage()
        _page_two(canvas, document)
        canvas.save()
    finally:
        _TONE_TEXT.reset(token)
    payload = output_path.read_bytes()
    return PdfArtifact(
        path=str(output_path.resolve()),
        page_count=2,
        sha256=hashlib.sha256(payload).hexdigest(),
        size_bytes=len(payload),
    )
