import type { CSSProperties } from "react";
import type { Report } from "@/lib/types";

/**
 * Smoothie colour tone → report surface colours. The whole report (cover + body) is tinted with the tone of the drink.
 * Mirrors TONES in backend/app/services/pdf_report_service.py so the PDF and the web report match.
 * `text` is checked ≥ 4.5:1 on `soft` and `tint`; `accent` is decorative only (never text).
 */
export type ReportTone = { label: string; soft: string; tint: string; line: string; accent: string; text: string };

export const REPORT_TONES: Record<string, ReportTone> = {
  orange: { label: "Tông cam giàu vitamin", soft: "#FFF1E3", tint: "#FFDDBF", line: "#FFCFA8", accent: "#FF8A3D", text: "#9A3D0B" },
  yellow: { label: "Tông vàng nhiệt đới", soft: "#FFF8D6", tint: "#FDEBA2", line: "#FADF7A", accent: "#FACC15", text: "#854D0E" },
  red: { label: "Tông đỏ mọng tươi", soft: "#FFEEF1", tint: "#FFD3DB", line: "#FEBFCB", accent: "#F43F5E", text: "#9F1239" },
  green: { label: "Tông xanh thanh mát", soft: "#F4FAE1", tint: "#E1F1B4", line: "#D3E99A", accent: "#8CC63F", text: "#3F6212" },
  purple: { label: "Tông tím chống oxy hóa", soft: "#F6F0FF", tint: "#E7DAFF", line: "#DCC8FF", accent: "#A855F7", text: "#6B21A8" },
  cream: { label: "Tông kem sữa dịu nhẹ", soft: "#FBF5EA", tint: "#F1E5CF", line: "#E8DABF", accent: "#D6B98C", text: "#6B5233" },
};

export function reportTone(report: Report): ReportTone {
  const firstGroup = report.ingredients.find((item) => item.used && item.colorGroup)?.colorGroup;
  return REPORT_TONES[report.coverColorGroup || firstGroup || "orange"] ?? REPORT_TONES.orange;
}

/** CSS variables consumed as bg-[var(--tone-soft)], text-[var(--tone-text)], … inside the report. */
export function toneStyle(tone: ReportTone): CSSProperties {
  return {
    "--tone-soft": tone.soft, "--tone-tint": tone.tint, "--tone-line": tone.line, "--tone-accent": tone.accent, "--tone-text": tone.text,
  } as CSSProperties;
}
