"use client";

import { useRef, useState, type KeyboardEvent, type ReactNode } from "react";
import { Badge } from "@/components/ui/badge";
import { Button, buttonClass } from "@/components/ui/button";
import { Icon } from "@/components/ui/icon";
import type { Report } from "@/lib/types";
import { IngredientAvatar } from "./ingredient-avatar";
import { NutrientRangeBars } from "./report/nutrient-range-bars";
import { ReportCover } from "./report/report-cover";
import { reportTone, toneStyle } from "./report/report-tone";
import { VerdictCard, verdictTone } from "./report/verdict-card";
import { PrepSteps, ProfileChips, ScoreTiles, TrustFooter } from "./report/report-summary";
import { IngredientSeasonTable, SeasonCalendar } from "./report/season-calendar";

const TABS = [{ id: "recipe", label: "Công thức" }, { id: "nutrition", label: "Phân tích cho bạn" }] as const;
type Tab = (typeof TABS)[number]["id"];

export function ReportView({ report, hometown, onToggleSaved, onCopy, onEditIngredients, onRegenerateStrict }: { report: Report; hometown: string; onToggleSaved: () => void; onCopy: (text: string) => void; onEditIngredients?: () => void; onRegenerateStrict?: () => void }) {
  const [tab, setTab] = useState<Tab>("recipe");
  const detail = report.detail ?? null;
  const inSeason = detail?.ingredients.some((item) => item.season.status === "in_season");
  const tabRefs = useRef<Record<Tab, HTMLButtonElement | null>>({ recipe: null, nutrition: null });
  const nutrients: [string, number | null, string][] = [
    ["Năng lượng", report.nutrition.calories, "kcal"], ["Protein", report.nutrition.protein, "g"], ["Carbohydrate", report.nutrition.carbs, "g"],
    ["Chất béo", report.nutrition.fat, "g"], ["Chất xơ", report.nutrition.fiber, "g"], ["Đường", report.nutrition.sugar, "g"],
  ];
  const onTabKey = (event: KeyboardEvent) => {
    if (event.key !== "ArrowRight" && event.key !== "ArrowLeft" && event.key !== "Home" && event.key !== "End") return;
    event.preventDefault();
    const index = TABS.findIndex((item) => item.id === tab);
    const next = event.key === "Home" ? 0 : event.key === "End" ? TABS.length - 1 : (index + (event.key === "ArrowRight" ? 1 : -1) + TABS.length) % TABS.length;
    setTab(TABS[next].id);
    tabRefs.current[TABS[next].id]?.focus();
  };

  return (
    <article style={toneStyle(reportTone(report))} className="overflow-hidden rounded-card border border-[var(--tone-line)] bg-[var(--tone-soft)] shadow-card" aria-labelledby={`report-${report.id}`}>
      <ReportCover report={report} />
      <div className="p-4 sm:p-6">
        <header className="flex flex-col gap-4 border-b border-[var(--tone-line)] pb-5 sm:flex-row sm:items-start sm:justify-between">
          <div className="min-w-0">
            <span className="flex flex-wrap gap-2">
              {detail?.verdict
                ? <Badge tone={verdictTone(detail.verdict.level)}>{detail.verdict.label}</Badge>
                : <Badge tone={report.decision === "pass" ? "good" : "warn"}>{report.decision === "pass" ? "Đã đạt kiểm tra" : "Cần xem xét"}</Badge>}
              {detail && inSeason && <Badge tone="good"><Icon name="leaf" className="size-3.5" />Đang vào mùa: Tháng {detail.month}</Badge>}
            </span>
            <h2 id={`report-${report.id}`} className="mt-3 text-2xl font-semibold text-[var(--tone-text)]">{report.name}</h2>
            <p className="mt-1 text-sm text-muted">
              {detail?.servingMl ? `≈ ${detail.servingMl} ml · ` : ""}{detail?.servings ?? 1} khẩu phần{detail?.mealContext ? ` · ${detail.mealContext.toLowerCase()}` : ""} · {report.createdAt} · Phiên bản {report.version}{report.aiModel && report.aiModel !== "deterministic-test-proposal" ? ` · Model ${report.aiModel}` : ""}
            </p>
          </div>
          <div className="flex flex-wrap gap-2">
            <Button size="sm" onClick={() => onCopy(report.name)}><Icon name="copy" className="size-4" />Sao chép</Button>
            {report.pdfUrl && <a className={buttonClass({ variant: "primary", size: "sm" })} href={report.pdfUrl}><Icon name="download" className="size-4" />Tải PDF 2 trang</a>}
            <Button size="sm" onClick={onToggleSaved} aria-pressed={report.saved}><Icon name="bookmark" className="size-4" />{report.saved ? "Đã lưu" : "Lưu báo cáo"}</Button>
          </div>
        </header>

        <div className="mt-5 flex gap-2 border-b border-[var(--tone-line)]" role="tablist" aria-label="Nội dung báo cáo">
          {TABS.map((item) => (
            <button key={item.id} ref={(node) => { tabRefs.current[item.id] = node; }} role="tab" id={`tab-${report.id}-${item.id}`} aria-controls={`panel-${report.id}-${item.id}`}
              aria-selected={tab === item.id} tabIndex={tab === item.id ? 0 : -1} onClick={() => setTab(item.id)} onKeyDown={onTabKey}
              className={`-mb-px border-b-2 px-3 pb-3 text-sm font-semibold ${tab === item.id ? "border-[var(--tone-accent)] text-[var(--tone-text)]" : "border-transparent text-muted hover:text-ink"}`}>{item.label}</button>
          ))}
        </div>

        <div role="tabpanel" id={`panel-${report.id}-${tab}`} aria-labelledby={`tab-${report.id}-${tab}`} tabIndex={0} className="mt-6 rounded-xl">
          {tab === "recipe" ? (
            <div className="space-y-6">
            {detail?.verdict && <VerdictCard verdict={detail.verdict} />}
            <div className="grid gap-6 xl:grid-cols-[minmax(0,1fr)_280px]">
              <div className="space-y-6">
                <Card title="Thành phần">
                  <ul>{report.ingredients.map((item) => (
                    <li key={item.name} className={`flex items-start justify-between gap-3 border-b border-line py-3 last:border-0 ${item.used ? "" : "opacity-60"}`}>
                      <span className="flex min-w-0 items-center gap-3">
                        <IngredientAvatar ingredient={{ id: item.name, name: item.name, kind: "fruit", image_url: item.imageUrl, color_group: item.colorGroup }} />
                        <span className="min-w-0">
                          <strong className="block text-sm text-strong">{item.name}{!item.used && " · không dùng"}</strong>
                          <span className="text-sm text-muted">{item.purpose}</span>
                        </span>
                      </span>
                      <strong className="shrink-0 text-sm">{item.amount}</strong>
                    </li>
                  ))}</ul>
                </Card>
                {report.tools.length > 0 && <Card title="Dụng cụ chuẩn bị"><ul className="flex flex-wrap gap-2">{report.tools.map((tool) => <li key={tool} className="rounded-lg bg-[var(--tone-tint)] px-3 py-2 text-sm text-[var(--tone-text)]">{tool}</li>)}</ul></Card>}
                {detail?.steps.length ? <PrepSteps detail={detail} /> : <Card title="Cách thực hiện">
                  <ol className="space-y-4">{report.steps.map((step, index) => (
                    <li key={step} className="flex gap-3"><span className="grid size-7 shrink-0 place-items-center rounded-full bg-[var(--tone-tint)] text-sm font-semibold text-[var(--tone-text)]">{index + 1}</span><p className="pt-0.5 text-sm leading-6 text-muted">{step}</p></li>
                  ))}</ol>
                </Card>}
              </div>
              <div className="space-y-4">
                <Card title="Tóm tắt một khẩu phần">
                  <dl className="grid grid-cols-2 gap-3">{nutrients.slice(0, 4).map(([label, value, unit]) => (
                    <div key={label} className="rounded-xl bg-[var(--tone-soft)] p-3"><dt className="text-xs text-muted">{label}</dt><dd className="mt-1 font-semibold text-strong">{value ?? "—"} {value !== null ? unit : ""}</dd></div>
                  ))}</dl>
                </Card>
                {detail?.warnings.length ? (
                  <section className="rounded-xl border border-yellow-line bg-yellow-soft p-4 text-sm leading-6 text-ink" aria-labelledby={`warnings-${report.id}`}>
                    <h3 id={`warnings-${report.id}`} className="font-semibold text-strong">Lưu ý trước khi dùng</h3>
                    <ul className="mt-2 list-disc space-y-1.5 pl-5">{detail.warnings.map((item) => <li key={item}>{item}</li>)}</ul>
                  </section>
                ) : report.warning && <div className="rounded-xl border border-yellow-line bg-yellow-soft p-4 text-sm leading-6 text-yellow-text"><strong className="block text-strong">Lưu ý</strong>{report.warning}</div>}
              </div>
            </div>
            {report.reason && <Card title="Phân tích cho bạn"><p className="text-sm leading-6 text-muted">{report.reason}</p></Card>}
            </div>
          ) : detail ? (
            <div className="space-y-5">
              {detail.profile && <ProfileChips profile={detail.profile} />}
              <ScoreTiles detail={detail} />
              <NutrientRangeBars rows={detail.nutrients} />
              <SeasonCalendar detail={detail} />
              <IngredientSeasonTable detail={detail} />
              <Card title="Nguồn và thông tin đã dùng">
                <ul className="list-disc space-y-2 pl-5 text-sm text-muted">{report.sources.map((source) => <li key={source}>{source}</li>)}<li>Hồ sơ tại thời điểm tạo · {hometown}</li></ul>
              </Card>
              <TrustFooter detail={detail} coverage={report.dataCoverage} />
            </div>
          ) : (
            <div className="space-y-5">
              <dl className="grid gap-3 sm:grid-cols-2 lg:grid-cols-3">{nutrients.map(([label, value, unit]) => (
                <div key={label} className="rounded-xl border border-[var(--tone-line)] bg-card p-4">
                  <dt className="text-sm text-muted">{label}</dt>
                  <dd className="mt-1 text-2xl font-semibold text-strong">{value ?? <span className="text-base">Chưa đủ dữ liệu</span>}{value !== null && <small className="ml-1 text-sm font-medium">{unit}</small>}</dd>
                  <span className="mt-2 block text-xs text-muted">Ước tính cho một khẩu phần</span>
                </div>
              ))}</dl>
              <Card title="Gợi ý dựa trên hướng dẫn dinh dưỡng">
                <p className="text-sm leading-6 text-muted">Công thức hạn chế đường thêm vào, ưu tiên chất xơ và protein thực vật. Chế độ ăn lành mạnh vẫn cần đa dạng thực phẩm, vận động phù hợp và theo dõi cùng chuyên gia nếu bạn có tình trạng sức khỏe cần lưu ý.</p>
                <p className="mt-3 text-xs text-muted">Eden Nutrition tổng hợp nội dung tham khảo, không phải tư vấn y tế cá nhân.</p>
              </Card>
              <Card title="Nguồn và thông tin đã dùng">
                <ul className="list-disc space-y-2 pl-5 text-sm text-muted">{report.sources.map((source) => <li key={source}>{source}</li>)}<li>Hồ sơ tại thời điểm tạo · {hometown}</li></ul>
              </Card>
            </div>
          )}
        </div>
        <div className="mt-6 rounded-xl border border-[var(--tone-line)] bg-card p-4 text-sm text-muted">
          <strong className="block text-base text-strong">Muốn thay đổi công thức?</strong>
          <p className="mt-1">Hỏi trợ lý bên dưới để so sánh hoặc tìm nguyên liệu phù hợp hơn, rồi chọn lại và tạo báo cáo mới.</p>
          {(onEditIngredients || onRegenerateStrict) && (
            <div className="mt-3 flex flex-wrap gap-2">
              {onEditIngredients && <Button size="sm" onClick={onEditIngredients}>Chỉnh nguyên liệu</Button>}
              {onRegenerateStrict && <Button size="sm" variant="ghost" onClick={onRegenerateStrict}>Tạo lại chỉ với nguyên liệu đã chọn</Button>}
            </div>
          )}
        </div>
      </div>
    </article>
  );
}

function Card({ title, children }: { title: string; children: ReactNode }) {
  return <section className="rounded-xl border border-[var(--tone-line)] bg-card p-4"><h3 className="mb-3 font-semibold text-[var(--tone-text)]">{title}</h3>{children}</section>;
}
