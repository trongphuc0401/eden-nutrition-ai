import { Button } from "@/components/ui/button";
import { ModelPicker } from "@/features/chat/model-picker";
import type { ChatModelList } from "@/lib/chat-api";

type ReportModelChoice = { list: ChatModelList | null; value: string | null; onChange: (model: string) => void };

function SmoothieEmblem() {
  return (
    <svg viewBox="0 0 96 96" fill="none" className="mx-auto size-16 sm:size-24" aria-hidden="true">
      <circle cx="48" cy="48" r="44" fill="var(--color-orange-soft)" />
      <circle cx="72" cy="24" r="14" fill="var(--color-yellow)" opacity=".35" />
      <circle cx="24" cy="70" r="12" fill="var(--color-lime)" opacity=".5" />
      <circle cx="67" cy="36" r="14" fill="var(--color-brand)" />
      <circle cx="67" cy="36" r="10.5" fill="var(--color-orange-soft)" />
      <path d="M67 27v18M58 36h18M60.6 29.6l12.8 12.8M73.4 29.6 60.6 42.4" stroke="var(--color-peach)" strokeWidth="2.2" strokeLinecap="round" />
      <path d="M55 18 48 44" stroke="var(--color-green-text)" strokeWidth="4" strokeLinecap="round" />
      <path d="M32 34h32l-4.5 40a6 6 0 0 1-6 5.3H42.5a6 6 0 0 1-6-5.3L32 34Z" fill="var(--color-card)" stroke="var(--color-line)" strokeWidth="2.5" />
      <path d="M34.5 45h27l-3.5 28a4 4 0 0 1-4 3.5H42a4 4 0 0 1-4-3.5L34.5 45Z" fill="var(--color-brand)" />
      <ellipse cx="48" cy="45" rx="13.5" ry="2.8" fill="var(--color-peach)" />
      <path d="M27 25c2-4.5 6.8-6.5 11-5.5-1 4.5-3.8 8-8.5 8.5-1.2.1-2.1-.6-2.5-3Z" fill="var(--color-lime)" />
      <path d="M24 44l1.2 3 3 1.2-3 1.2-1.2 3-1.2-3-3-1.2 3-1.2z" fill="var(--color-brand)" />
    </svg>
  );
}

export function EmptyWorkspace({
  selectIngredients,
  start,
  startStrict,
  outsideScope = false,
  hasSelected = false,
  reportModel,
}: {
  selectIngredients: () => void;
  start: () => void;
  startStrict?: () => void;
  outsideScope?: boolean;
  hasSelected?: boolean;
  reportModel?: ReportModelChoice;
}) {
  return (
    <div className="grid place-items-center rounded-card border border-dashed border-line bg-warm px-4 py-5 text-center sm:min-h-[420px] sm:p-6">
      <div className="w-full max-w-lg">
        <SmoothieEmblem />
        <h2 className="mt-3 text-xl font-semibold leading-snug text-strong sm:mt-4 sm:text-2xl">Tạo ly sinh tố hợp với bạn</h2>
        <p className="mt-2 text-sm leading-6 text-muted sm:mt-3 sm:text-base sm:leading-7">Bạn có thể chọn nguyên liệu yêu thích, hoặc để AI tự đề xuất công thức dựa trên hồ sơ, khẩu vị, dị ứng và chuẩn dinh dưỡng.</p>
        {outsideScope && <p className="mt-4 rounded-xl border border-yellow-line bg-yellow-soft p-3.5 text-left text-sm leading-6 text-yellow-text sm:mt-5 sm:p-4">Hồ sơ có BMI dưới 23 (ngoài nhóm thừa cân/béo phì trong thử nghiệm). Bạn vẫn có thể tạo công thức và báo cáo PDF; AI sẽ điều chỉnh mức năng lượng phù hợp thể trạng của bạn.</p>}
        <div className="mt-5 flex flex-col justify-center gap-2.5 sm:mt-6 sm:flex-row sm:flex-wrap sm:gap-3">
          <Button onClick={selectIngredients}>Chọn nguyên liệu</Button>
          <Button variant="primary" onClick={start}>{hasSelected ? "Tạo báo cáo PDF" : "AI tự đề xuất & tạo PDF"}</Button>
        </div>
        {hasSelected && startStrict && (
          <div className="mt-2.5">
            <Button size="sm" variant="ghost" onClick={startStrict}>Chỉ dùng nguyên liệu đã chọn (không thêm gợi ý)</Button>
          </div>
        )}
        {reportModel?.list && reportModel.value && (
          <div className="mt-3 inline-flex max-w-full items-center justify-center gap-1 rounded-full border border-line bg-card py-0.5 pl-3 pr-1.5 text-xs text-muted sm:mt-4">
            <span className="shrink-0">Model báo cáo:</span>
            <ModelPicker
              models={reportModel.list.models}
              value={reportModel.value}
              onChange={reportModel.onChange}
              aiEnabled={reportModel.list.enabled}
              placement="up"
              align="center"
              inactiveMessage="Máy chủ đang chạy chế độ mô phỏng (mock). Lựa chọn sẽ áp dụng khi bật chế độ AI cho báo cáo."
            />
          </div>
        )}
      </div>
    </div>
  );
}
