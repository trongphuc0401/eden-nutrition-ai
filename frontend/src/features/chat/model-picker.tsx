"use client";

import { useEffect, useRef, useState, type KeyboardEvent } from "react";
import { Icon } from "@/components/ui/icon";
import type { ChatModel } from "@/lib/chat-api";

type Props = {
  models: ChatModel[];
  value: string;
  onChange: (model: string) => void;
  /** locked while an answer is streaming, so one answer never mixes two models */
  disabled?: boolean;
  /** false when the backend answers from data templates only */
  aiEnabled: boolean;
  /** opens upward from bottom prompt bar, or downward inside panels */
  placement?: "up" | "down";
  /** full-width bordered trigger for panel sidebars */
  fullWidth?: boolean;
  /** horizontal alignment of the dropdown menu when not fullWidth */
  align?: "left" | "right" | "center";
  /** compact pill trigger for single-row prompt composer */
  compact?: boolean;
  /** override notice shown when AI mode is off */
  inactiveMessage?: string;
};

function modelBadge(item: ChatModel): { text: string; className: string } {
  if (item.free !== false) return { text: "Miễn phí", className: "bg-green-soft text-green-text" };
  if (item.available === false) return { text: "Cần API key", className: "bg-yellow-soft text-yellow-text" };
  return { text: "OpenAI", className: "bg-orange-soft text-action" };
}

/** Model dropdown beside the chat input or inside the report context panel. */
export function ModelPicker({ models, value, onChange, disabled, aiEnabled, placement = "up", fullWidth = false, align = "right", compact = false, inactiveMessage }: Props) {
  const [open, setOpen] = useState(false);
  const rootRef = useRef<HTMLDivElement>(null);
  const buttonRef = useRef<HTMLButtonElement>(null);
  const itemRefs = useRef<(HTMLButtonElement | null)[]>([]);
  const current = models.find((item) => item.id === value) ?? models[0];

  useEffect(() => {
    if (!open) return;
    const outside = (event: MouseEvent) => {
      if (rootRef.current && !rootRef.current.contains(event.target as Node)) setOpen(false);
    };
    document.addEventListener("mousedown", outside);
    const selected = Math.max(0, models.findIndex((item) => item.id === value));
    itemRefs.current[selected]?.focus({ preventScroll: true });
    return () => document.removeEventListener("mousedown", outside);
  }, [open, models, value]);

  const close = () => { setOpen(false); buttonRef.current?.focus(); };
  const choose = (id: string) => { onChange(id); close(); };

  const menuKeys = (event: KeyboardEvent<HTMLDivElement>) => {
    const items = itemRefs.current.filter(Boolean) as HTMLButtonElement[];
    const index = items.indexOf(document.activeElement as HTMLButtonElement);
    if (event.key === "Escape") { event.preventDefault(); close(); }
    else if (event.key === "ArrowDown") { event.preventDefault(); items[(index + 1) % items.length]?.focus(); }
    else if (event.key === "ArrowUp") { event.preventDefault(); items[(index - 1 + items.length) % items.length]?.focus(); }
    else if (event.key === "Home") { event.preventDefault(); items[0]?.focus(); }
    else if (event.key === "End") { event.preventDefault(); items[items.length - 1]?.focus(); }
    else if (event.key === "Tab") setOpen(false);
  };

  if (!current) return null;
  const badge = modelBadge(current);
  const menuPosition = placement === "down" ? "top-full mt-2" : "bottom-full mb-2";
  const menuAlign = fullWidth ? "left-0 w-full" : align === "center" ? "left-1/2 -translate-x-1/2 w-72 max-w-[calc(100vw-2rem)]" : align === "left" ? "left-0 w-76 max-w-[calc(100vw-2rem)]" : "right-0 w-76 max-w-[calc(100vw-2rem)]";

  return (
    <div ref={rootRef} className={`relative ${fullWidth ? "w-full" : align === "center" || compact ? "" : "ml-auto"}`}>
      <button
        ref={buttonRef}
        type="button"
        onClick={() => setOpen((prev) => !prev)}
        onKeyDown={(event) => { if (event.key === "ArrowUp" || event.key === "ArrowDown") { event.preventDefault(); setOpen(true); } }}
        disabled={disabled}
        aria-haspopup="menu"
        aria-expanded={open}
        aria-label={`Model AI: ${current.label}. Đổi model`}
        className={`flex items-center gap-1.5 text-xs font-medium transition focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-brand disabled:cursor-not-allowed disabled:opacity-60 ${fullWidth
            ? "min-h-10 w-full justify-between rounded-xl border border-line bg-card px-3 py-2 text-ink hover:border-peach hover:bg-orange-soft/50"
            : compact
              ? "min-h-9 rounded-full px-1.5 text-muted hover:bg-orange-soft hover:text-ink sm:px-2.5"
              : "min-h-8 rounded-lg px-2 text-muted hover:bg-orange-soft hover:text-ink"
          }`}
      >
        <span className="flex min-w-0 items-center gap-1 sm:gap-1.5">
          <Icon name="sparkles" className="size-3.5 shrink-0 text-action" />
          <span className={compact ? "max-w-[78px] truncate sm:max-w-none" : "truncate"}>{current.label}</span>
          <span className={`${compact ? "hidden sm:inline-flex" : "inline-flex"} shrink-0 rounded-full px-1.5 py-px text-[10px] font-semibold ${badge.className}`}>{badge.text}</span>
        </span>
        <Icon name="chevronDown" className={`size-3.5 shrink-0 transition-transform ${open ? "rotate-180" : ""}`} />
      </button>
      {open && (
        <div role="menu" aria-label="Chọn model AI" onKeyDown={menuKeys}
          className={`absolute z-50 rounded-2xl border border-line bg-card p-1.5 shadow-card ${menuPosition} ${menuAlign}`}>
          {models.map((item, index) => {
            const selected = item.id === current.id;
            const prev = index > 0 ? models[index - 1] : null;
            const showGroup = index === 0 || (item.free !== false) !== (prev?.free !== false);
            const itemBadge = modelBadge(item);
            return (
              <div key={item.id}>
                {showGroup && (
                  <p className={`px-3 pb-1 text-xs font-semibold text-subtle ${index === 0 ? "pt-1" : "mt-1 border-t border-line pt-2"}`}>
                    {item.free !== false ? "Miễn phí · Z.AI" : "OpenAI · Tiết kiệm"}
                  </p>
                )}
                <button
                  ref={(node) => { itemRefs.current[index] = node; }}
                  type="button"
                  role="menuitemradio"
                  aria-checked={selected}
                  onClick={() => choose(item.id)}
                  className={`flex w-full items-start gap-2.5 rounded-xl px-3 py-2 text-left transition hover:bg-orange-soft focus-visible:bg-orange-soft focus-visible:outline-none ${selected ? "bg-orange-soft/60" : ""}`}
                >
                  <span className="min-w-0 flex-1">
                    <span className="flex items-center gap-1.5">
                      <span className="text-sm font-medium text-ink">{item.label}</span>
                      <span className={`rounded-full px-1.5 py-px text-[10px] font-semibold ${itemBadge.className}`}>{itemBadge.text}</span>
                    </span>
                    <span className="block text-xs text-muted">{item.description}</span>
                  </span>
                  {selected && <Icon name="check" className="mt-0.5 size-4 shrink-0 text-action" />}
                </button>
              </div>
            );
          })}
          {!aiEnabled ? (
            <p className="mx-1 mt-1 rounded-xl bg-yellow-soft px-3 py-2 text-xs text-yellow-text">
              {inactiveMessage ?? "Máy chủ đang trả lời theo dữ liệu có sẵn, chưa dùng AI. Lựa chọn sẽ áp dụng khi bật chế độ AI."}
            </p>
          ) : current.available === false && (
            <p className="mx-1 mt-1 rounded-xl bg-yellow-soft px-3 py-2 text-xs text-yellow-text">
              Chưa cấu hình OPENAI_API_KEY trên máy chủ. Thêm key vào backend/.env để gọi {current.label}.
            </p>
          )}
        </div>
      )}
    </div>
  );
}
