"use client";

import { useEffect, useRef, useState, type KeyboardEvent } from "react";
import { MEDICAL_DISCLAIMER } from "@/features/privacy/privacy-policy";
import { Button } from "@/components/ui/button";
import { Icon } from "@/components/ui/icon";
import { ModelPicker } from "@/features/chat/model-picker";
import type { ChatModelList } from "@/lib/chat-api";

const SUGGESTIONS = [
  "Tìm hiểu dinh dưỡng của ổi",
  "Trái cây nào ít đường?",
  "So sánh cam và bưởi",
  "Tạo sinh tố phù hợp hồ sơ của tôi",
];
const MAX_PROMPT_LENGTH = 1000;

type ModelChoice = { list: ChatModelList | null; value: string | null; onChange: (model: string) => void };

export function PromptBox({
  onSubmit,
  busy,
  onStop,
  showSuggestions,
  model,
  initialValue = "",
}: {
  onSubmit: (prompt: string) => void;
  busy: boolean;
  onStop: () => void;
  showSuggestions: boolean;
  model?: ModelChoice;
  initialValue?: string;
}) {
  const [value, setValue] = useState(initialValue);
  const textareaRef = useRef<HTMLTextAreaElement>(null);

  useEffect(() => {
    if (initialValue) textareaRef.current?.focus({ preventScroll: true });
  }, [initialValue]);

  const submit = () => { if (value.trim() && !busy) { onSubmit(value.trim()); setValue(""); } };
  const keyDown = (event: KeyboardEvent<HTMLTextAreaElement>) => {
    if (event.key === "Enter" && !event.shiftKey && !event.nativeEvent.isComposing) { event.preventDefault(); submit(); }
  };
  return (
    <section className="rounded-card border border-peach bg-warm p-3 shadow-card sm:p-4">
      <label htmlFor="prompt" className={showSuggestions ? "text-sm text-muted" : "sr-only"}>Hỏi trợ lý về dinh dưỡng, hoặc yêu cầu tạo công thức và báo cáo PDF</label>
      {showSuggestions && (
        <div className="scrollbar-none -mx-1 mt-3 flex gap-2 overflow-x-auto px-1 sm:flex-wrap">
          {SUGGESTIONS.map((text) => <Button key={text} size="sm" className="shrink-0 font-normal" onClick={() => onSubmit(text)} disabled={busy}>{text}</Button>)}
        </div>
      )}
      <div className={`flex items-end gap-2 ${showSuggestions ? "mt-3" : ""}`}>
        <textarea ref={textareaRef} id="prompt" value={value} onChange={(event) => setValue(event.target.value)} onKeyDown={keyDown} rows={1}
          maxLength={MAX_PROMPT_LENGTH}
          className="field max-h-40 min-h-11 resize-none [field-sizing:content]" placeholder="Ví dụ: Tạo sinh tố ít đường từ ổi hoặc hỏi dinh dưỡng của cam…" />
        {busy
          ? <Button icon className="size-11 shrink-0" onClick={onStop} aria-label="Dừng câu trả lời" title="Dừng câu trả lời"><Icon name="stop" className="size-4" /></Button>
          : <Button variant="primary" icon className="size-11 shrink-0" onClick={submit} disabled={!value.trim()} aria-label="Gửi câu hỏi"><Icon name="send" className="size-4" /></Button>}
      </div>
      <div className="mt-2 flex items-center justify-between gap-2">
        <p className="hidden text-xs text-subtle sm:block">
          {busy ? "Trợ lý đang trả lời… bấm nút Dừng nếu muốn ngắt." : "Enter để gửi · Shift + Enter để xuống dòng"}
          {value.length >= 750 && <span className="ml-2 font-medium text-muted">({value.length}/{MAX_PROMPT_LENGTH})</span>}
        </p>
        {model?.list && model.value && (
          <ModelPicker models={model.list.models} value={model.value} onChange={model.onChange} disabled={busy} aiEnabled={model.list.enabled} />
        )}
      </div>
      <p className="mt-2 text-xs leading-5 text-muted">{MEDICAL_DISCLAIMER}</p>
    </section>
  );
}
