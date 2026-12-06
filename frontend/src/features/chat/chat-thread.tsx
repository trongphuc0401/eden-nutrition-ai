"use client";

import { Fragment, useEffect, useRef, type ReactNode } from "react";
import { Badge } from "@/components/ui/badge";
import type { ChatAction, ChatCard, NutritionKey } from "@/lib/chat-api";
import { scrollWithin } from "@/lib/scroll";
import { FruitGallery } from "./fruit-gallery";
import type { ChatMessage } from "./use-chat";

const COLUMNS: { key: NutritionKey; label: string; unit: string }[] = [
  { key: "calories", label: "Năng lượng", unit: "kcal" },
  { key: "protein", label: "Protein", unit: "g" },
  { key: "carbohydrate", label: "Carbohydrate", unit: "g" },
  { key: "fat", label: "Chất béo", unit: "g" },
  { key: "fiber", label: "Chất xơ", unit: "g" },
  { key: "sugar", label: "Đường", unit: "g" },
];

type Props = {
  messages: ChatMessage[];
  onAction: (action: ChatAction) => void;
  onRetry: (prompt: string, assistantId?: string) => void;
  onEditPrompt?: (prompt: string) => void;
  onCopy: (text: string) => void;
  busy: boolean;
};

function isNearBottom(el: HTMLElement | null): boolean {
  if (!el) return true;
  let box = el.parentElement;
  while (box && !/(auto|scroll)/.test(getComputedStyle(box).overflowY)) box = box.parentElement;
  if (!box) return true;
  return box.scrollHeight - box.scrollTop - box.clientHeight < 160;
}

/** Conversation with the nutrition agent: user turns, agent steps, answers, nutrition tables and next actions. */
export function ChatThread({ messages, onAction, onRetry, onEditPrompt, onCopy, busy }: Props) {
  const endRef = useRef<HTMLDivElement>(null);
  const last = messages[messages.length - 1];
  useEffect(() => {
    if (last?.state === "streaming") {
      if (isNearBottom(endRef.current)) scrollWithin(endRef.current, "end", "auto");
      return;
    }
    scrollWithin(endRef.current, "end", "smooth");
  }, [messages.length, last?.text.length, last?.state]);

  return (
    <section aria-label="Cuộc trò chuyện với trợ lý dinh dưỡng" className="mx-auto w-full max-w-3xl">
      <ol className="space-y-6" aria-live="polite">
        {messages.map((message) => (
          <li key={message.id}>
            {message.role === "user"
              ? <UserMessage text={message.text} />
              : <AssistantMessage message={message} onAction={onAction} onRetry={onRetry} onEditPrompt={onEditPrompt} onCopy={onCopy} busy={busy} />}
          </li>
        ))}
      </ol>
      <div ref={endRef} />
    </section>
  );
}

function UserMessage({ text }: { text: string }) {
  return (
    <div className="ml-auto w-fit max-w-[85%] rounded-3xl border border-line/80 bg-orange-soft px-4 py-2.5 text-[15px] leading-6 text-ink sm:max-w-[75%]">
      <span className="sr-only">Bạn: </span>{text}
    </div>
  );
}

function AssistantMessage({ message, onAction, onRetry, onEditPrompt, onCopy, busy }: { message: ChatMessage } & Omit<Props, "messages">) {
  const thinking = message.state === "streaming" && !message.text;
  return (
    <article className="w-full py-1 text-ink">
      <span className="sr-only">Trợ lý: </span>
      {thinking && <AgentSteps steps={message.steps} active />}
      {message.gallery && <div className={thinking ? "mt-3" : undefined}><FruitGallery gallery={message.gallery} /></div>}
      {message.text && <RichText text={message.text} />}
      {message.state === "streaming" && message.text && <p className="mt-2 text-xs text-subtle">Đang viết câu trả lời…</p>}
      {message.cards.map((card, index) => <NutritionTable key={index} card={card} />)}
      {message.state === "error" && (
        <div className="mt-3 rounded-xl border border-coral-line bg-coral-soft p-3 text-sm text-coral-strong" role="alert">
          <p className="font-semibold">Trợ lý chưa trả lời được</p>
          <p className="mt-1">{message.error}</p>
          {message.prompt && (
            <div className="mt-2.5 flex flex-wrap gap-2">
              <button type="button" onClick={() => onRetry(message.prompt!, message.id)} disabled={busy}
                className="rounded-lg bg-action px-3 py-1.5 text-xs font-semibold text-white transition hover:bg-action-hover disabled:opacity-50">
                Thử lại
              </button>
              {onEditPrompt && (
                <button type="button" onClick={() => onEditPrompt(message.prompt!)}
                  className="rounded-lg border border-coral-line bg-card px-3 py-1.5 text-xs font-semibold text-coral-strong hover:bg-white">
                  Sửa câu hỏi
                </button>
              )}
            </div>
          )}
        </div>
      )}
      {message.state === "stopped" && (
        <div className="mt-3 rounded-xl border border-yellow-line bg-yellow-soft p-3 text-sm text-yellow-text">
          <p>Bạn đã dừng câu trả lời này. Câu hỏi vẫn được giữ để bạn hỏi lại hoặc chỉnh sửa.</p>
          {message.prompt && (
            <div className="mt-2 flex flex-wrap gap-2">
              <button type="button" onClick={() => onRetry(message.prompt!, message.id)} disabled={busy}
                className="rounded-lg bg-card px-3 py-1.5 text-xs font-semibold text-strong border border-line hover:bg-orange-soft disabled:opacity-50">
                Hỏi lại
              </button>
              {onEditPrompt && (
                <button type="button" onClick={() => onEditPrompt(message.prompt!)}
                  className="rounded-lg border border-line bg-card px-3 py-1.5 text-xs font-semibold text-strong hover:bg-orange-soft">
                  Sửa câu hỏi
                </button>
              )}
            </div>
          )}
        </div>
      )}
      {message.state === "done" && message.actions.length > 0 && <ActionRow actions={message.actions} onAction={onAction} disabled={busy} />}
      {message.state !== "streaming" && (
        <footer className="mt-3 flex flex-wrap items-center gap-1.5 pt-1 text-xs text-muted">
          {message.text && <button type="button" className="rounded-lg px-2 py-1 font-semibold hover:bg-orange-soft" onClick={() => onCopy(message.text)}>Sao chép</button>}
          {message.prompt && <button type="button" className="rounded-lg px-2 py-1 font-semibold hover:bg-orange-soft disabled:opacity-50" onClick={() => onRetry(message.prompt!, message.id)} disabled={busy}>Hỏi lại</button>}
          {message.prompt && onEditPrompt && <button type="button" className="rounded-lg px-2 py-1 font-semibold hover:bg-orange-soft" onClick={() => onEditPrompt(message.prompt!)}>Sửa câu hỏi</button>}
          {message.steps.length > 0 && (
            <details className="min-w-0">
              <summary className="cursor-pointer rounded-lg px-2 py-1 font-semibold hover:bg-orange-soft">Các bước AI đã làm</summary>
              <AgentSteps steps={message.steps} />
            </details>
          )}
          {message.dataSource && (
            <span className="ml-auto rounded-full border border-line px-2 py-0.5">
              Dữ liệu: {message.dataSource === "supabase" ? "cơ sở dữ liệu dinh dưỡng" : "bộ dữ liệu nội bộ"}{message.datasetVersion ? ` · ${message.datasetVersion}` : ""}
            </span>
          )}
        </footer>
      )}
    </article>
  );
}

function AgentSteps({ steps, active = false }: { steps: string[]; active?: boolean }) {
  return (
    <ol className={active ? "space-y-1 rounded-xl border border-yellow-line bg-yellow-soft p-3 text-sm text-yellow-text" : "mt-2 space-y-1 pl-2 text-xs"}>
      {steps.map((step, index) => {
        const current = active && index === steps.length - 1;
        return (
          <li key={`${step}-${index}`} className="flex items-start gap-2">
            <span aria-hidden="true" className={current ? "mt-1.5 size-2 shrink-0 animate-pulse rounded-full bg-yellow" : "mt-1.5 size-2 shrink-0 rounded-full bg-green"} />
            <span>{step}{current ? "" : <span className="sr-only"> (xong)</span>}</span>
          </li>
        );
      })}
    </ol>
  );
}

function ActionRow({ actions, onAction, disabled }: { actions: ChatAction[]; onAction: (action: ChatAction) => void; disabled: boolean }) {
  const primary = actions.find((action) => action.type === "create_report");
  const others = actions.filter((action) => action !== primary);
  return (
    <div className="mt-4 flex flex-col gap-2 sm:flex-row sm:flex-wrap sm:items-center">
      {primary && <button type="button" className="btn btn-primary w-full disabled:cursor-not-allowed disabled:opacity-60 sm:w-auto" onClick={() => onAction(primary)} disabled={disabled}>{disabled ? "Đang tạo báo cáo công thức…" : primary.label}</button>}
      {others.map((action) => (
        <button key={`${action.type}-${action.label}`} type="button" onClick={() => onAction(action)} disabled={disabled}
          className={action.type === "open_picker" ? "btn btn-secondary w-full sm:w-auto" : "min-h-10 rounded-xl border border-line bg-card px-3.5 py-2 text-sm hover:border-peach disabled:opacity-50"}>
          {action.label}
        </button>
      ))}
    </div>
  );
}

function NutritionTable({ card }: { card: ChatCard }) {
  return (
    <div className="mt-4">
      <div className="space-y-3 sm:hidden">
        {card.rows.map((row) => (
          <section key={row.ingredient_id} className="rounded-2xl border border-line bg-warm/60 p-3.5" aria-label={`${row.name} trên ${card.basis}`}>
            <div className="flex flex-wrap items-baseline justify-between gap-2">
              <h4 className="text-base font-semibold text-strong">{row.name}</h4>
              <span className="text-xs font-medium text-muted">Trên {card.basis}</span>
            </div>
            {(row.in_season_now !== null || row.allergens.length > 0 || !row.verified) && (
              <div className="mt-1.5 flex flex-wrap gap-1.5">
                {row.in_season_now !== null && <Badge tone={row.in_season_now ? "good" : "neutral"}>{row.in_season_now ? "Đang mùa" : "Trái mùa"}</Badge>}
                {row.allergens.map((allergen) => <Badge key={allergen} tone="alert">{allergen}</Badge>)}
                {!row.verified && <Badge tone="warn">Chưa xác minh</Badge>}
              </div>
            )}
            <dl className="mt-3 grid grid-cols-2 gap-2">
              {COLUMNS.map((column) => {
                const value = row.per_100g[column.key];
                return (
                  <div key={column.key} className="rounded-xl border border-line/80 bg-card px-3 py-2">
                    <dt className="text-xs text-muted">{column.label}</dt>
                    <dd className="mt-0.5 text-sm font-semibold text-strong tabular-nums">
                      {value === null || value === undefined ? <span className="font-normal text-subtle">chưa có</span> : `${Math.round(value * 10) / 10} ${column.unit}`}
                    </dd>
                  </div>
                );
              })}
            </dl>
          </section>
        ))}
      </div>
      <div className="hidden overflow-x-auto rounded-2xl border border-line bg-card sm:block">
        <table className="w-full text-left text-sm">
          <caption className="bg-warm px-4 py-2.5 text-left text-xs font-semibold text-muted">Giá trị dinh dưỡng trên {card.basis}</caption>
          <thead className="border-t border-line text-xs text-muted">
            <tr>
              <th scope="col" className="px-4 py-2.5 font-semibold">Nguyên liệu</th>
              {COLUMNS.map((column) => <th key={column.key} scope="col" className="px-3 py-2.5 text-right font-semibold">{column.label}<span className="block font-normal">{column.unit}</span></th>)}
            </tr>
          </thead>
          <tbody>
            {card.rows.map((row) => (
              <tr key={row.ingredient_id} className="border-t border-line/80">
                <th scope="row" className="px-4 py-3 font-semibold text-strong">
                  {row.name}
                  <span className="mt-1 flex flex-wrap gap-1 font-normal">
                    {row.in_season_now !== null && <Badge tone={row.in_season_now ? "good" : "neutral"}>{row.in_season_now ? "Đang mùa" : "Trái mùa"}</Badge>}
                    {row.allergens.map((allergen) => <Badge key={allergen} tone="alert">{allergen}</Badge>)}
                    {!row.verified && <Badge tone="warn">Chưa xác minh</Badge>}
                  </span>
                </th>
                {COLUMNS.map((column) => {
                  const value = row.per_100g[column.key];
                  return <td key={column.key} className="px-3 py-3 text-right tabular-nums">{value === null || value === undefined ? <span className="text-subtle">chưa có</span> : Math.round(value * 10) / 10}</td>;
                })}
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </div>
  );
}


/** Minimal safe formatter for agent text: headings, "- "/"* " bullets, numbered lists and **bold** (no HTML injection). */
function RichText({ text }: { text: string }) {
  const blocks = text.split(/\n{2,}/);
  return (
    <div className="space-y-3.5 text-[15px] leading-7 text-ink sm:text-base sm:leading-7">
      {blocks.map((block, index) => {
        const lines = block.split("\n").filter(Boolean);
        if (lines.length === 1 && /^(-{3,}|\*{3,})$/.test(lines[0].trim())) {
          return <hr key={index} className="border-line" />;
        }
        if (lines.length === 1 && /^#{1,3}\s+/.test(lines[0])) {
          return <h3 key={index} className="text-base font-semibold text-strong">{inline(lines[0].replace(/^#{1,3}\s+/, ""))}</h3>;
        }
        const bullets = lines.every((line) => /^[-*]\s+/.test(line));
        if (bullets) return <ul key={index} className="list-disc space-y-1 pl-5">{lines.map((line, i) => <li key={i}>{inline(line.replace(/^[-*]\s+/, ""))}</li>)}</ul>;
        const numbered = lines.every((line) => /^\d+\.\s+/.test(line));
        if (numbered) return <ol key={index} className="list-decimal space-y-1 pl-5">{lines.map((line, i) => <li key={i}>{inline(line.replace(/^\d+\.\s+/, ""))}</li>)}</ol>;
        return (
          <p key={index}>
            {lines.map((line, i) => (
              <Fragment key={i}>
                {i > 0 && <br />}
                {/^[-*]\s+/.test(line)
                  ? <>• {inline(line.replace(/^[-*]\s+/, ""))}</>
                  : /^#{1,3}\s+/.test(line)
                    ? <strong className="font-semibold text-strong">{inline(line.replace(/^#{1,3}\s+/, ""))}</strong>
                    : inline(line)}
              </Fragment>
            ))}
          </p>
        );
      })}
    </div>
  );
}

function inline(text: string): ReactNode[] {
  return text.split(/(\*\*[^*]+\*\*)/g).filter(Boolean).map((part, index) =>
    part.startsWith("**") && part.endsWith("**") ? <strong key={index} className="font-semibold">{part.slice(2, -2)}</strong> : <Fragment key={index}>{part}</Fragment>);
}
