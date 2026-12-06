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
    return (
      <figure className="mb-3 w-full max-w-sm">
        <GalleryPhoto item={items[0]} className="aspect-[4/3] w-full" />
        <GalleryCaption item={items[0]} />
      </figure>
    );
  }

  return (
    <div className="-mx-1 mb-3 overflow-x-auto pb-1 focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-peach"
      tabIndex={0} role="region" aria-label={label}>
      <ul className="flex snap-x snap-mandatory gap-3 px-1">
        {items.map((item) => (
          <li key={item.ingredient_id} className="w-32 shrink-0 snap-start sm:w-36">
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
  const frame = `relative overflow-hidden rounded-card border border-line ${className}`;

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
