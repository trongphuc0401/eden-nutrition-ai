import { Button } from "@/components/ui/button";
import { Icon } from "@/components/ui/icon";
import { ModelPicker } from "@/features/chat/model-picker";
import type { ChatModelList } from "@/lib/chat-api";

type ReportModelChoice = { list: ChatModelList | null; value: string | null; onChange: (model: string) => void };

export function EmptyWorkspace({
  selectIngredients,
  start,
  outsideScope = false,
  hasSelected = false,
  reportModel,
}: {
  selectIngredients: () => void;
  start: () => void;
  outsideScope?: boolean;
  hasSelected?: boolean;
  reportModel?: ReportModelChoice;
}) {
  return (
    <div className="grid min-h-[420px] place-items-center rounded-card border border-dashed border-line bg-warm p-6 text-center">
      <div className="max-w-lg">
        <span className="mx-auto grid size-16 place-items-center rounded-3xl bg-orange-soft text-brand"><Icon name="cup" className="size-8" /></span>
        <h2 className="mt-5 text-2xl font-semibold text-strong">Tạo công thức sinh tố phù hợp với bạn</h2>
        <p className="mt-3 leading-7 text-muted">Bạn có thể chọn nguyên liệu yêu thích, hoặc để AI tự đề xuất công thức dựa trên hồ sơ, khẩu vị, dị ứng và chuẩn dinh dưỡng.</p>
        {outsideScope && <p className="mt-5 rounded-xl border border-yellow-line bg-yellow-soft p-4 text-left text-sm leading-6 text-yellow-text">Hồ sơ có BMI dưới 23 (ngoài nhóm thừa cân/béo phì trong thử nghiệm). Bạn vẫn có thể tạo công thức và báo cáo PDF; AI sẽ điều chỉnh mức năng lượng phù hợp thể trạng của bạn.</p>}
        <div className="mt-6 flex flex-col justify-center gap-3 sm:flex-row">
          <Button onClick={selectIngredients}>Chọn nguyên liệu</Button>
          <Button variant="primary" onClick={start}>{hasSelected ? "Tạo báo cáo PDF" : "AI tự đề xuất & tạo PDF"}</Button>
        </div>
        {reportModel?.list && reportModel.value && (
          <div className="mt-4 inline-flex flex-wrap items-center justify-center gap-1.5 rounded-xl border border-line bg-card px-3 py-1.5 text-xs text-muted">
            <span>Model báo cáo:</span>
            <ModelPicker
              models={reportModel.list.models}
              value={reportModel.value}
              onChange={reportModel.onChange}
              aiEnabled={reportModel.list.enabled}
              placement="up"
              inactiveMessage="Máy chủ đang chạy chế độ mô phỏng (mock). Lựa chọn sẽ áp dụng khi bật chế độ AI cho báo cáo."
            />
          </div>
        )}
      </div>
    </div>
  );
}
