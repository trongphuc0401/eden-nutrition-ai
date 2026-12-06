"use client";

import { useState } from "react";
import { ContentImage } from "@/components/ui/content-image";
import type { Report } from "@/lib/types";
import { reportTone } from "./report-tone";

export function ReportCover({ report }: { report: Report }) {
  const [failedCoverUrl, setFailedCoverUrl] = useState<string | null>(null);
  const [failedThumbs, setFailedThumbs] = useState<Record<string, boolean>>({});

  const coverUrl = report.coverImageUrl ?? null;
  if (coverUrl && failedCoverUrl !== coverUrl) {
    return (
      <div className="relative overflow-hidden border-b border-[var(--tone-line)] bg-[var(--tone-soft)]">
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

  const tone = reportTone(report);

  return (
    <div className={`relative flex aspect-[12/5] max-h-56 w-full items-center justify-between gap-4 overflow-hidden border-b border-[var(--tone-line)] bg-gradient-to-br from-[var(--tone-tint)] to-[var(--tone-soft)] px-5 py-4 sm:px-8`}>
      <div aria-hidden="true" className={`pointer-events-none absolute -right-12 -top-12 size-48 rounded-full blur-2xl bg-[var(--tone-accent)]/25`} />
      <div aria-hidden="true" className={`pointer-events-none absolute -bottom-16 left-10 size-44 rounded-full blur-2xl bg-[var(--tone-accent)]/25`} />
      <div className="relative z-10 min-w-0 max-w-sm">
        <span className={`inline-flex items-center rounded-full border px-3 py-1 text-xs font-semibold shadow-sm border-[var(--tone-line)] bg-card/90 text-[var(--tone-text)]`}>
          {tone.label}
        </span>
        <p className="mt-2.5 hidden text-sm leading-5 text-ink sm:block">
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
