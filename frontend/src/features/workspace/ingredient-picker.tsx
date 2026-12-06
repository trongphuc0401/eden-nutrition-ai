"use client";

import { useMemo, useState } from "react";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Icon } from "@/components/ui/icon";
import { Modal } from "@/components/ui/modal";
import type { Ingredient } from "@/lib/types";
import { IngredientAvatar } from "./ingredient-avatar";

export type CatalogStatus = "loading" | "ready" | "error";
type FilterKind = "all" | "in" | "fruit" | "support";

const FILTERS: { id: FilterKind; label: string }[] = [
  { id: "all", label: "Tất cả" },
  { id: "in", label: "Đang mùa" },
  { id: "fruit", label: "Trái cây" },
  { id: "support", label: "Hạt & nền" },
];

function missingLabel(missing?: string[]): string | null {
  if (!missing?.length) return null;
  if (missing.includes("sugar")) return "Thiếu số liệu đường";
  return "Thiếu vài chỉ số";
}

type Props = {
  open: boolean; catalog: Ingredient[]; status: CatalogStatus; onRetry: () => void;
  selectedIds: string[]; setSelectedIds: (ids: string[]) => void; close: () => void;
};

export function IngredientPicker({ open, catalog, status, onRetry, selectedIds, setSelectedIds, close }: Props) {
  const [query, setQuery] = useState("");
  const [filter, setFilter] = useState<FilterKind>("all");
  const results = useMemo(() => {
    const q = query.trim().toLowerCase();
    return catalog.filter((ingredient) => {
      if (filter === "in" && ingredient.seasonal !== "in") return false;
      if (filter === "fruit" && ingredient.kind !== "fruit") return false;
      if (filter === "support" && ingredient.kind !== "support") return false;
      return !q || ingredient.name.toLowerCase().includes(q);
    });
  }, [catalog, query, filter]);
  const toggle = (id: string) => setSelectedIds(selectedIds.includes(id) ? selectedIds.filter((item) => item !== id) : [...selectedIds, id]);

  return (
    <Modal open={open} onClose={close} labelledBy="ingredient-title" panelClassName="flex flex-col p-5">
      <div className="mb-4 flex items-start justify-between gap-4">
        <div>
          <h2 id="ingredient-title" className="text-xl font-semibold text-strong">Chọn nguyên liệu của bạn</h2>
          <p className="mt-1 text-sm leading-6 text-muted">AI chỉ dùng trái cây và nguyên liệu phụ bạn chọn; có thể thêm nước và đá.</p>
        </div>
        <Button variant="ghost" icon onClick={close} aria-label="Đóng"><Icon name="close" /></Button>
      </div>
      <label className="relative mb-3 block">
        <span className="sr-only">Tìm nguyên liệu</span>
        <Icon name="search" className="pointer-events-none absolute left-3.5 top-1/2 size-4 -translate-y-1/2 text-subtle" />
        <input className="field pl-10" type="search" value={query} onChange={(event) => setQuery(event.target.value)} placeholder="Tìm trái cây hoặc nguyên liệu phụ..." data-autofocus disabled={status !== "ready"} />
      </label>
      <div className="scrollbar-none -mx-1 mb-4 flex gap-1.5 overflow-x-auto px-1" role="group" aria-label="Lọc danh mục nguyên liệu">
        {FILTERS.map((item) => {
          const active = filter === item.id;
          return (
            <button key={item.id} type="button" onClick={() => setFilter(item.id)} aria-pressed={active} disabled={status !== "ready"}
              className={`min-h-8 shrink-0 rounded-full border px-3 text-xs font-semibold transition ${active ? "border-brand bg-orange-soft text-action" : "border-line bg-card text-muted hover:border-peach hover:text-ink"}`}>
              {item.label}
            </button>
          );
        })}
      </div>

      <div className="min-h-48" aria-busy={status === "loading"}>
        {status === "loading" && (
          <ul className="grid gap-2 sm:grid-cols-2" aria-label="Đang tải danh mục">
            {Array.from({ length: 6 }, (_, index) => <li key={index} className="h-16 animate-pulse rounded-xl bg-neutral-soft" />)}
          </ul>
        )}
        {status === "error" && (
          <div className="grid place-items-center rounded-xl border border-coral-line bg-coral-soft p-6 text-center" role="alert">
            <p className="font-semibold text-coral-strong">Không tải được danh mục nguyên liệu</p>
            <p className="mt-1 text-sm text-muted">Kiểm tra kết nối rồi thử lại. Các lựa chọn hiện tại vẫn được giữ.</p>
            <Button size="sm" className="mt-4" onClick={onRetry}><Icon name="refresh" className="size-4" />Thử lại</Button>
          </div>
        )}
        {status === "ready" && results.length === 0 && (
          <div className="rounded-xl border border-dashed border-line p-6 text-center">
            <p className="font-semibold text-strong">{query ? `Không có nguyên liệu khớp “${query}”` : "Không có nguyên liệu trong mục này"}</p>
            <p className="mt-1 text-sm text-muted">Thử tên khác hoặc bỏ bộ lọc để xem toàn bộ danh mục.</p>
            <Button size="sm" variant="ghost" className="mt-3" onClick={() => { setQuery(""); setFilter("all"); }}>Xem tất cả</Button>
          </div>
        )}
        {status === "ready" && results.length > 0 && (
          <ul className="grid max-h-[48dvh] gap-2 overflow-y-auto sm:grid-cols-2">
            {results.map((ingredient) => {
              const checked = selectedIds.includes(ingredient.id);
              return (
                <li key={ingredient.id}>
                  <label className={`flex min-h-16 cursor-pointer items-center gap-3 rounded-xl border p-3 transition ${checked ? "border-brand bg-orange-soft" : "border-line bg-card hover:border-peach"}`}>
                    <input className="size-4 accent-action" type="checkbox" checked={checked} onChange={() => toggle(ingredient.id)} />
                    <IngredientAvatar ingredient={ingredient} />
                    <span className="min-w-0 flex-1">
                      <span className="block text-sm font-semibold text-strong">{ingredient.name}</span>
                      <span className="block truncate text-xs text-muted" title={ingredient.source ? `Nguồn: ${ingredient.source}` : undefined}>
                        {ingredient.kind === "fruit" ? ingredient.region : "Nguyên liệu phụ"}
                        {missingLabel(ingredient.missing_nutrients) && ` · ${missingLabel(ingredient.missing_nutrients)}`}
                      </span>
                    </span>
                    <SeasonBadge seasonal={ingredient.seasonal} />
                  </label>
                </li>
              );
            })}
          </ul>
        )}
      </div>

      <div className="mt-5 flex flex-col-reverse gap-2 sm:flex-row sm:items-center sm:justify-between">
        <div>{selectedIds.length > 0 && <Button size="sm" variant="ghost" onClick={() => setSelectedIds([])}>Bỏ chọn hết</Button>}</div>
        <div className="flex flex-col-reverse gap-2 sm:flex-row">
          <Button onClick={close}>Hủy</Button>
          <Button variant="primary" onClick={close}>Dùng {selectedIds.length} nguyên liệu</Button>
        </div>
      </div>
    </Modal>
  );
}

function SeasonBadge({ seasonal }: { seasonal: Ingredient["seasonal"] }) {
  if (seasonal === "in") return <Badge tone="good">Đang mùa</Badge>;
  if (seasonal === "out") return <Badge tone="warn">Trái mùa</Badge>;
  return <Badge>Chưa rõ mùa</Badge>;
}
