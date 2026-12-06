"use client";

import { useState } from "react";
import type { ChatGallery, GalleryItem } from "@/lib/chat-api";
import { ingredientTint } from "@/features/workspace/ingredient-avatar";

/**
 * Photos of the ingredients an answer is about. It arrives before the text, so the user recognises the fruit
 * while the answer streams. One ingredient gets a large photo; several become a swipeable strip.
 * Every tile keeps a fixed aspect ratio (no layout shift), shows a soft placeholder while loading and falls back
 * to a tinted initial when the photo is missing or fails to load.
 */
export function FruitGallery({ gallery }: { gallery: ChatGallery }) {
  const items = gallery.items;
  if (items.length === 0) return null;
  const single = items.length === 1;
  const label = single ? `Ảnh ${items[0].name}` : `Ảnh ${items.length} nguyên liệu trong câu trả lời`;

  if (single) {
    const item = items[0];
    const credit = [item.image?.author, item.image?.license].filter(Boolean).join(" · ");
    return (
      <figure className="mb-3 flex items-center gap-3.5 rounded-2xl border border-line bg-warm/70 p-2.5 sm:gap-4 sm:p-3">
        <GalleryPhoto item={item} className="size-20 shrink-0 sm:size-24" />
        <figcaption className="min-w-0 flex-1">
          <span className="inline-block rounded-full bg-orange-soft px-2.5 py-0.5 text-xs font-semibold text-action">
            {item.category === "fruit" ? "Trái cây" : "Nguyên liệu"}
          </span>
          <span className="mt-1 block truncate text-base font-semibold text-strong sm:text-lg">{item.name}</span>
          {credit && <span className="mt-0.5 block truncate text-xs text-subtle" title={`Ảnh: ${credit}`}>Ảnh: {credit}</span>}
        </figcaption>
      </figure>
    );
  }

  return (
    <div className="-mx-1 mb-3 overflow-x-auto pb-1 focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-peach"
      tabIndex={0} role="region" aria-label={label}>
      <ul className="flex snap-x snap-mandatory gap-3 px-1">
        {items.map((item) => (
          <li key={item.ingredient_id} className="w-28 shrink-0 snap-start sm:w-32">
            <figure>
              <GalleryPhoto item={item} className="aspect-square w-full" />
              <GalleryCaption item={item} />
            </figure>
          </li>
        ))}
      </ul>
    </div>
  );
}

function GalleryPhoto({ item, className }: { item: GalleryItem; className: string }) {
  const url = item.image?.url ?? null;
  const [state, setState] = useState<"loading" | "loaded" | "failed">(url ? "loading" : "failed");
  const frame = `relative overflow-hidden rounded-xl border border-line ${className}`;

  if (!url || state === "failed") {
    const tint = ingredientTint(item.ingredient_id, item.category, item.color_group);
    return (
      <div className={`${frame} grid place-items-center ${tint}`} role="img" aria-label={`${item.name} (chưa có ảnh)`}>
        <span aria-hidden="true" className="text-3xl font-semibold">{item.name.trim().charAt(0).toUpperCase()}</span>
      </div>
    );
  }

  return (
    <div className={`${frame} bg-cream`}>
      {state === "loading" && <span aria-hidden="true" className="absolute inset-0 animate-pulse bg-orange-soft motion-reduce:animate-none" />}
      <img
        src={url}
        alt={item.name}
        loading="lazy"
        decoding="async"
        referrerPolicy="no-referrer"
        onLoad={() => setState("loaded")}
        onError={() => setState("failed")}
        className={`size-full object-cover transition-opacity duration-200 motion-reduce:transition-none ${state === "loaded" ? "opacity-100" : "opacity-0"}`}
      />
    </div>
  );
}

function GalleryCaption({ item }: { item: GalleryItem }) {
  const credit = [item.image?.author, item.image?.license].filter(Boolean).join(" · ");
  return (
    <figcaption className="mt-1.5 min-w-0">
      <span className="block truncate text-sm font-semibold text-strong">{item.name}</span>
      {credit && <span className="block truncate text-xs text-subtle" title={`Ảnh: ${credit}`}>Ảnh: {credit}</span>}
    </figcaption>
  );
}
