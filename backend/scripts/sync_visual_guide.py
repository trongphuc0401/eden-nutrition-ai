"""Sync visual metadata, image links, and smoothie cover presets from the Google Sheet into PostgreSQL."""
from __future__ import annotations

import argparse
import json
import re
import subprocess
import sys
from pathlib import Path
from typing import Any
from urllib.parse import parse_qsl, urlencode, urlparse, urlunparse

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")

BACKEND_ROOT = Path(__file__).resolve().parents[1]
sys.path.append(str(BACKEND_ROOT))

from sqlalchemy import text  # noqa: E402
from app.database import engine  # noqa: E402

DEFAULT_SHEET_ID = "1Lz0khh34enp7poqcmX3n6sCE4ghsw5eVz-ZdnO7w7IY"
VALID_COLORS = {"orange", "yellow", "red", "green", "purple", "cream", "neutral"}
URL_RE = re.compile(r"https?://[^\s,;\"]+")


def clean_image_url(raw: str | None) -> str | None:
    """Normalize a direct image URL (strip tracking utm_* params from Wikimedia links)."""
    text_val = (raw or "").strip()
    if not text_val:
        return None
    if text_val.startswith("/images/"):
        return text_val
    parsed = urlparse(text_val)
    if parsed.scheme not in {"http", "https"} or not parsed.netloc:
        return None
    if "wikimedia.org" in parsed.netloc and parsed.query:
        kept = [(k, v) for k, v in parse_qsl(parsed.query, keep_blank_values=True) if not k.startswith("utm_")]
        parsed = parsed._replace(query=urlencode(kept))
    return urlunparse(parsed)


def _read_sheet_range(spreadsheet_id: str, cell_range: str) -> list[list[str]]:
    proc = subprocess.run(
        ["gsheets", "readonly", "read", spreadsheet_id, cell_range, "--json"],
        capture_output=True,
        text=True,
        encoding="utf-8",
        check=True,
        shell=sys.platform.startswith("win"),
    )
    return json.loads(proc.stdout or "[]")


def _cell(row: list[str], index: int) -> str:
    return row[index].strip() if index < len(row) and row[index] is not None else ""


def _resolve_status(status_label: str, image_url: str | None, existing_status: str | None) -> str:
    normalized = status_label.lower()
    if not image_url:
        return "missing"
    if "đã duyệt" in normalized or "verified" in normalized:
        return "verified"
    if existing_status == "verified" and "cần thay" not in normalized and "thiếu" not in normalized:
        return "verified"
    return "auto"


def sync_from_sheet(spreadsheet_id: str) -> dict[str, int]:
    catalog_rows = _read_sheet_range(spreadsheet_id, "'Danh Mục Nguyên Liệu'!A2:O500")
    needs_rows = _read_sheet_range(spreadsheet_id, "'Cần Bổ Sung Hoặc Thay'!A2:Q200")
    cover_rows = _read_sheet_range(spreadsheet_id, "'Ảnh Bìa Sinh Tố'!A6:K20")

    merged: dict[str, dict[str, Any]] = {}
    for row in catalog_rows:
        code = _cell(row, 0)
        if not code:
            continue
        merged[code] = {
            "ingredient_code": code,
            "color_group": _cell(row, 5) or None,
            "visual_role": _cell(row, 6) or None,
            "visual_shape": _cell(row, 7) or None,
            "cover_image_file": _cell(row, 8) or None,
            "status_label": _cell(row, 9),
            "image_issue": _cell(row, 10) or None,
            "image_suggestion": _cell(row, 11) or None,
            "image_url": clean_image_url(_cell(row, 12)),
            "image_license": _cell(row, 13) or None,
            "image_assignee": None,
            "image_notes": None,
        }

    for row in needs_rows:
        code = _cell(row, 0)
        if not code:
            continue
        entry = merged.setdefault(
            code,
            {
                "ingredient_code": code,
                "color_group": _cell(row, 5) or None,
                "visual_role": _cell(row, 6) or None,
                "visual_shape": _cell(row, 7) or None,
                "cover_image_file": _cell(row, 8) or None,
                "status_label": "",
                "image_issue": None,
                "image_suggestion": None,
                "image_url": None,
                "image_license": None,
                "image_assignee": None,
                "image_notes": None,
            },
        )
        if _cell(row, 5):
            entry["color_group"] = _cell(row, 5)
        if _cell(row, 6):
            entry["visual_role"] = _cell(row, 6)
        if _cell(row, 7):
            entry["visual_shape"] = _cell(row, 7)
        if _cell(row, 8):
            entry["cover_image_file"] = _cell(row, 8)
        if _cell(row, 9):
            entry["status_label"] = _cell(row, 9)
        if _cell(row, 10):
            entry["image_issue"] = _cell(row, 10)
        if _cell(row, 11):
            entry["image_suggestion"] = _cell(row, 11)
        needs_url = clean_image_url(_cell(row, 12))
        if needs_url:
            entry["image_url"] = needs_url
        if _cell(row, 13):
            entry["image_license"] = _cell(row, 13)
        entry["image_assignee"] = _cell(row, 15) or None
        entry["image_notes"] = _cell(row, 16) or None

    updated_ingredients = 0
    skipped_ingredients = 0
    with_images = 0
    updated_covers = 0

    with engine.begin() as conn:
        existing = {
            row[0]: row[1]
            for row in conn.execute(text("SELECT ingredient_code, image_status FROM ingredients")).fetchall()
        }
        for code, data in merged.items():
            if code not in existing:
                skipped_ingredients += 1
                continue
            color_group = data["color_group"] if data["color_group"] in VALID_COLORS else None
            image_url = data["image_url"]
            if image_url:
                with_images += 1
            image_status = _resolve_status(data["status_label"], image_url, existing[code])
            conn.execute(
                text("""
                    UPDATE ingredients
                       SET color_group = :color_group,
                           visual_role = :visual_role,
                           visual_shape = :visual_shape,
                           cover_image_file = :cover_image_file,
                           image_issue = :image_issue,
                           image_suggestion = :image_suggestion,
                           image_url = COALESCE(:image_url, image_url),
                           image_license = COALESCE(:image_license, image_license),
                           image_status = :image_status,
                           image_assignee = :image_assignee,
                           image_notes = :image_notes,
                           updated_at = NOW()
                     WHERE ingredient_code = :ingredient_code
                """),
                {
                    "ingredient_code": code,
                    "color_group": color_group,
                    "visual_role": data["visual_role"],
                    "visual_shape": data["visual_shape"],
                    "cover_image_file": data["cover_image_file"],
                    "image_issue": data["image_issue"],
                    "image_suggestion": data["image_suggestion"],
                    "image_url": image_url,
                    "image_license": data["image_license"],
                    "image_status": image_status,
                    "image_assignee": data["image_assignee"],
                    "image_notes": data["image_notes"],
                },
            )
            updated_ingredients += 1

        for row in cover_rows:
            color_group = _cell(row, 0)
            cover_file = _cell(row, 1)
            if color_group not in VALID_COLORS or not cover_file:
                continue
            primary_url = clean_image_url(_cell(row, 6))
            notes = _cell(row, 10) or None
            variants = [
                cleaned
                for raw_url in URL_RE.findall(notes or "")
                if (cleaned := clean_image_url(raw_url)) and cleaned != primary_url
            ]
            conn.execute(
                text("""
                    INSERT INTO smoothie_cover_images (
                        color_group, cover_image_file, style_guide, example_ingredients,
                        target_variants, image_url, image_license, variant_urls, assignee, notes, updated_at
                    ) VALUES (
                        :color_group, :cover_image_file, :style_guide, :example_ingredients,
                        :target_variants, :image_url, :image_license, :variant_urls, :assignee, :notes, NOW()
                    )
                    ON CONFLICT (color_group) DO UPDATE SET
                        cover_image_file = EXCLUDED.cover_image_file,
                        style_guide = EXCLUDED.style_guide,
                        example_ingredients = EXCLUDED.example_ingredients,
                        target_variants = EXCLUDED.target_variants,
                        image_url = COALESCE(EXCLUDED.image_url, smoothie_cover_images.image_url),
                        image_license = COALESCE(EXCLUDED.image_license, smoothie_cover_images.image_license),
                        variant_urls = CASE
                            WHEN cardinality(EXCLUDED.variant_urls) > 0 THEN EXCLUDED.variant_urls
                            ELSE smoothie_cover_images.variant_urls
                        END,
                        assignee = COALESCE(EXCLUDED.assignee, smoothie_cover_images.assignee),
                        notes = COALESCE(EXCLUDED.notes, smoothie_cover_images.notes),
                        updated_at = NOW()
                """),
                {
                    "color_group": color_group,
                    "cover_image_file": cover_file,
                    "style_guide": _cell(row, 2),
                    "example_ingredients": _cell(row, 4) or None,
                    "target_variants": _cell(row, 5) or None,
                    "image_url": primary_url,
                    "image_license": _cell(row, 7) or None,
                    "variant_urls": variants,
                    "assignee": _cell(row, 9) or None,
                    "notes": notes,
                },
            )
            updated_covers += 1

    return {
        "updated_ingredients": updated_ingredients,
        "skipped_ingredients": skipped_ingredients,
        "ingredients_with_links": with_images,
        "updated_covers": updated_covers,
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--sheet-id", default=DEFAULT_SHEET_ID)
    args = parser.parse_args()
    summary = sync_from_sheet(args.sheet_id)
    print(json.dumps(summary, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
