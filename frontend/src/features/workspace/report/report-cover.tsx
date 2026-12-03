"use client";

import { useState } from "react";
import { ContentImage } from "@/components/ui/content-image";
import type { Report } from "@/lib/types";

const COVER_THEMES: Record<string, { bg: string; chip: string; label: string; glow: string }> = {
  orange: {
    bg: "from-[#FFF3E8] via-[#FFF9F0] to-[#FFFDF5]",
    chip: "bg-card/90 text-action border-peach",
    label: "Tông cam giàu vitamin",
    glow: "bg-[#FED7AA]/40",
  },
  yellow: {
    bg: "from-[#FFF8D6] via-[#FFFDF2] to-[#FFFDF5]",
    chip: "bg-card/90 text-yellow-text border-yellow-line",
    label: "Tông vàng nhiệt đới",
    glow: "bg-[#FDE68A]/45",
  },
  red: {
    bg: "from-[#FFF0F3] via-[#FFF8F9] to-[#FFFDF5]",
    chip: "bg-card/90 text-coral-strong border-coral-line",
    label: "Tông đỏ mọng tươi",
    glow: "bg-[#FECDD3]/45",
  },
  green: {
    bg: "from-[#F3FCE7] via-[#F9FEF2] to-[#FFFDF5]",
    chip: "bg-card/90 text-green-text border-green-line",
    label: "Tông xanh thanh mát",
    glow: "bg-[#D9F99D]/50",
  },
  purple: {
    bg: "from-[#FAF5FF] via-[#FDF9FF] to-[#FFFDF5]",
    chip: "bg-card/90 text-[#7E22CE] border-[#E9D5FF]",
    label: "Tông tím chống oxy hóa",
    glow: "bg-[#E9D5FF]/45",
  },
  cream: {
    bg: "from-[#F9F4EB] via-[#FCF9F3] to-[#FFFDF5]",
    chip: "bg-card/90 text-strong border-line",
    label: "Tông kem sữa dịu nhẹ",
    glow: "bg-[#F1E7D8]/70",
  },
};

export function ReportCover({ report }: { report: Report }) {
  const [failedCoverUrl, setFailedCoverUrl] = useState<string | null>(null);
  const [failedThumbs, setFailedThumbs] = useState<Record<string, boolean>>({});

  const coverUrl = report.coverImageUrl ?? null;
  if (coverUrl && failedCoverUrl !== coverUrl) {
    return (
      <div className="relative overflow-hidden border-b border-line bg-cream">
        <img
          src={coverUrl}
          alt={report.coverImageAlt || report.name}
          loading="lazy"
          referrerPolicy="no-referrer"
          onError={() => setFailedCoverUrl(coverUrl)}
          className="aspect-[12/5] max-h-56 w-full object-cover"
        />
      </div>
    );
  }

  const ingredientPhotos = report.ingredients
    .filter((item) => item.used && item.imageUrl && !failedThumbs[item.imageUrl])
    .slice(0, 4);

  if (ingredientPhotos.length === 0) {
    return (
      <div className="relative">
        <ContentImage name="reportCover" sizes="(min-width: 1280px) 800px, 100vw" className="aspect-[12/5] max-h-56" />
      </div>
    );
  }

  const firstGroup = report.ingredients.find((item) => item.used && item.colorGroup)?.colorGroup;
  const theme = COVER_THEMES[report.coverColorGroup || firstGroup || "orange"] ?? COVER_THEMES.orange;

  return (
    <div className={`relative flex aspect-[12/5] max-h-56 w-full items-center justify-between gap-4 overflow-hidden border-b border-line bg-gradient-to-br ${theme.bg} px-5 py-4 sm:px-8`}>
      <div aria-hidden="true" className={`pointer-events-none absolute -right-12 -top-12 size-48 rounded-full blur-2xl ${theme.glow}`} />
      <div aria-hidden="true" className={`pointer-events-none absolute -bottom-16 left-10 size-44 rounded-full blur-2xl ${theme.glow}`} />
      <div className="relative z-10 min-w-0 max-w-sm">
        <span className={`inline-flex items-center rounded-full border px-3 py-1 text-xs font-semibold shadow-sm ${theme.chip}`}>
          {theme.label}
        </span>
        <p className="mt-2.5 hidden text-sm leading-5 text-muted sm:block">
          Kết hợp từ {ingredientPhotos.map((item) => item.name).join(", ")}.
        </p>
      </div>
      <div className="relative z-10 flex shrink-0 items-center">
        {ingredientPhotos.map((item, index) => (
          <div
            key={`${item.name}-${item.imageUrl}`}
            className={`${index > 0 ? "-ml-3 sm:-ml-4" : ""} size-16 overflow-hidden rounded-full border-2 border-white bg-card shadow-card sm:size-24`}
            title={item.name}
          >
            <img
              src={item.imageUrl ?? ""}
              alt={item.name}
              loading="lazy"
              referrerPolicy="no-referrer"
              onError={() => {
                if (item.imageUrl) {
                  setFailedThumbs((prev) => ({ ...prev, [item.imageUrl!]: true }));
                }
              }}
              className="size-full object-cover"
            />
          </div>
        ))}
      </div>
    </div>
  );
}
