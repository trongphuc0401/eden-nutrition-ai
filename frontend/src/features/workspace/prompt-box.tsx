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
    <section aria-label="Nhập câu hỏi dinh dưỡng">
      {showSuggestions && (
        <div className="scrollbar-none -mx-3 mb-2 flex gap-2 overflow-x-auto px-3 pb-0.5 sm:mx-0 sm:mb-2.5 sm:flex-wrap sm:px-0">
          {SUGGESTIONS.map((text) => <Button key={text} size="sm" className="shrink-0 rounded-full font-normal" onClick={() => onSubmit(text)} disabled={busy}>{text}</Button>)}
        </div>
      )}
      <p className="mb-1.5 text-center text-xs leading-4 text-subtle sm:hidden" title={MEDICAL_DISCLAIMER}>Gợi ý tham khảo, không thay thế tư vấn bác sĩ.</p>
      <p className="mb-1.5 hidden text-center text-xs leading-4 text-subtle sm:block">{MEDICAL_DISCLAIMER}</p>
      <div className="flex items-end gap-1.5 rounded-[28px] border border-line bg-card p-1.5 pl-3 shadow-card transition focus-within:border-brand focus-within:ring-[3px] focus-within:ring-brand/15 sm:gap-2 sm:pl-4">
        <label htmlFor="prompt" className="sr-only">Hỏi trợ lý về dinh dưỡng, hoặc yêu cầu tạo công thức và báo cáo PDF</label>
        <textarea ref={textareaRef} id="prompt" value={value} onChange={(event) => setValue(event.target.value)} onKeyDown={keyDown} rows={1}
          maxLength={MAX_PROMPT_LENGTH}
          className="max-h-36 min-h-11 w-full min-w-0 flex-1 resize-none bg-transparent py-2.5 text-base leading-6 text-ink placeholder:text-subtle focus:outline-none sm:min-h-10 sm:py-2 sm:text-[15px] [field-sizing:content]" placeholder="Hỏi về dinh dưỡng…" />
        {value.length >= 750 && <span className="mb-2.5 shrink-0 text-xs font-medium text-muted">{value.length}/{MAX_PROMPT_LENGTH}</span>}
        {model?.list && model.value && (
          <div className="mb-1 shrink-0 sm:mb-0.5">
            <ModelPicker models={model.list.models} value={model.value} onChange={model.onChange} disabled={busy} aiEnabled={model.list.enabled} compact />
          </div>
        )}
        {busy
          ? <Button icon className="size-11 shrink-0 rounded-full sm:size-10" onClick={onStop} aria-label="Dừng câu trả lời" title="Dừng câu trả lời"><Icon name="stop" className="size-4" /></Button>
          : <Button variant="primary" icon className="size-11 shrink-0 rounded-full sm:size-10" onClick={submit} disabled={!value.trim()} aria-label="Gửi câu hỏi"><Icon name="send" className="size-4" /></Button>}
      </div>
    </section>
  );
}
