"use client";

import { useState } from "react";
import type { Ingredient } from "@/lib/types";

// Tints come from the brand palette; the pick is a stable hash of the id, so any new item from the API gets a look without code changes.
const FRUIT_TINTS = ["bg-orange-soft text-action", "bg-yellow-soft text-yellow-text", "bg-coral-soft text-coral-strong", "bg-green-soft text-green-text"];
const SUPPORT_TINT = "bg-neutral-soft text-muted";
const COLOR_TINTS: Record<string, string> = {
  orange: "bg-orange-soft text-action",
  yellow: "bg-yellow-soft text-yellow-text",
  red: "bg-coral-soft text-coral-strong",
  green: "bg-green-soft text-green-text",
  purple: "bg-[#F3E8FF] text-[#7E22CE]",
  cream: "bg-cream text-strong",
};

function hash(text: string) { let value = 0; for (const char of text) value = (value * 31 + char.charCodeAt(0)) >>> 0; return value; }

/** Brand tint for an ingredient without a usable photo: its color group first, else a stable pick by id. */
export function ingredientTint(id: string, kind: string | null | undefined, colorGroup: string | null | undefined): string {
  return (colorGroup && COLOR_TINTS[colorGroup]) || (kind === "fruit" ? FRUIT_TINTS[hash(id) % FRUIT_TINTS.length] : SUPPORT_TINT);
}

type AvatarIngredient =Pick<Ingredient, "id" | "name" | "kind" | "image_url" | "color_group"> & { imageUrl?: string | null; colorGroup?: string | null };

/** Visual marker using DB image URL when available, falling back cleanly to a color-group initial avatar. */
export function IngredientAvatar({ ingredient, size = "md" }: { ingredient: AvatarIngredient; size?: "sm" | "row" | "md" }) {
  const imageUrl = ingredient.image_url ?? ingredient.imageUrl ?? null;
  const colorGroup = ingredient.color_group ?? ingredient.colorGroup ?? null;
  const [failedUrl, setFailedUrl] = useState<string | null>(null);

  const tint = ingredientTint(ingredient.id, ingredient.kind, colorGroup);
  const dimensions = size === "sm" ? "size-5 text-[0.65rem]" : size === "row" ? "size-8 text-xs" : "size-10 text-base";

  if (imageUrl && failedUrl !== imageUrl) {
    return (
      <img
        src={imageUrl}
        alt=""
        aria-hidden="true"
        loading="lazy"
        referrerPolicy="no-referrer"
        onError={() => setFailedUrl(imageUrl)}
        className={`shrink-0 rounded-full border border-line bg-cream object-cover ${dimensions}`}
      />
    );
  }

  return <span aria-hidden="true" className={`grid shrink-0 place-items-center rounded-full font-semibold ${dimensions} ${tint}`}>{ingredient.name.trim().charAt(0).toUpperCase()}</span>;
}
