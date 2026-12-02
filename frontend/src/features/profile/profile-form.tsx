"use client";

import { useMemo, useState } from "react";
import { Button } from "@/components/ui/button";
import { Field, NumberField, SelectField } from "@/components/ui/field";
import { Icon } from "@/components/ui/icon";
import { MultiCombobox, type ComboOption } from "@/components/ui/multi-combobox";
import type { CatalogStatus } from "@/features/workspace/ingredient-picker";
import { ALLERGY_GROUPS, bmi, BMI_SCOPE_MIN, isTastePreference, profileSummary, TASTE_PREFERENCES, VIETNAM_PROVINCES } from "@/lib/profile";
import type { Ingredient, Profile } from "@/lib/types";

const STEPS = [
  { title: "Thông tin cơ thể", copy: "Giúp AI tạo công thức phù hợp hơn. Bạn luôn có thể sửa sau." },
  { title: "Dị ứng & ghi chú", copy: "Xác nhận rõ giúp hệ thống không tự suy đoán rủi ro sức khỏe." },
  { title: "Khẩu vị, nguyên liệu & quê quán", copy: "Dùng để điều chỉnh hương vị và ưu tiên nguyên liệu đang mùa ở khu vực của bạn." },
  { title: "Xem lại hồ sơ", copy: "Kiểm tra lần cuối trước khi lưu." },
];
const FALLBACK_INGREDIENTS = ["Ổi", "Xoài", "Cam", "Bưởi", "Chuối tây", "Bơ", "Thanh long", "Dứa Tây", "Dưa chuột", "Rau bina", "Yến mạch", "Hạt chia", "Sữa đậu nành"];
const toOptions = (values: string[]) => values.map((value) => ({ value, label: value }));

type Props = {
  profile: Profile;
  save: (profile: Profile) => void;
  cancel: () => void;
  onboarding: boolean;
  catalog?: Ingredient[];
  catalogStatus?: CatalogStatus;
  onRetryCatalog?: () => void;
};

export function ProfileForm({ profile, save, cancel, onboarding, catalog = [], catalogStatus = "ready", onRetryCatalog }: Props) {
  const [draft, setDraft] = useState(profile);
  const [step, setStep] = useState(0);
  const set = <K extends keyof Profile>(key: K, value: Profile[K]) => setDraft((old) => ({ ...old, [key]: value }));
  const canContinue = (step !== 0 || (draft.age >= 18 && Boolean(draft.gender) && draft.heightCm >= 100 && draft.weightKg > 25))
    && (step !== 2 || Boolean(draft.hometown.trim()))
    && (step !== 3 || Boolean(draft.hometown.trim()));
  const last = step === STEPS.length - 1;

  const tasteValues = useMemo(() => draft.preferences.filter(isTastePreference), [draft.preferences]);
  const favoriteIngredients = useMemo(() => draft.preferences.filter((item) => !isTastePreference(item)), [draft.preferences]);

  const ingredientOptions = useMemo<ComboOption[]>(() => {
    if (catalog.length > 0) {
      return catalog.map((item) => ({
        value: item.name,
        label: item.name,
        hint: item.kind === "fruit" ? "Trái cây" : "Nguyên liệu phụ",
      }));
    }
    return FALLBACK_INGREDIENTS.map((name) => ({ value: name, label: name }));
  }, [catalog]);

  const setTastes = (nextTastes: string[]) => set("preferences", [...nextTastes, ...favoriteIngredients]);
  const setFavoriteIngredients = (nextFavorites: string[]) => set("preferences", [...tasteValues, ...nextFavorites]);
  const hasProduceAllergy = draft.allergies.includes("Trái cây / Rau củ");

  return (
    <section className="soft-card mx-auto w-full max-w-3xl overflow-hidden" aria-labelledby="profile-step-title">
      <div className="border-b border-line bg-cream p-5 sm:p-6">
        <p className="text-sm font-semibold text-action">Bước {step + 1}/{STEPS.length}</p>
        <div className="mt-2 flex gap-1.5" aria-hidden="true">{STEPS.map((item, index) => <span key={item.title} className={`h-1.5 flex-1 rounded-full ${index <= step ? "bg-brand" : "bg-line"}`} />)}</div>
        <h2 id="profile-step-title" className="mt-4 text-2xl font-semibold text-strong">{STEPS[step].title}</h2>
        <p className="mt-1 text-sm text-muted">{STEPS[step].copy}</p>
      </div>

      <div className="min-h-80 p-5 sm:p-6">
        {step === 0 && (
          <div className="grid gap-4 sm:grid-cols-2">
            <NumberField label="Tuổi" min={18} value={draft.age} onChange={(value) => set("age", value)} />
            <SelectField label="Giới tính" value={draft.gender} options={toOptions(["Nữ", "Nam", "Khác"])} onChange={(value) => set("gender", value)} />
            <NumberField label="Chiều cao (cm)" min={100} value={draft.heightCm} onChange={(value) => set("heightCm", value)} />
            <NumberField label="Cân nặng (kg)" min={26} value={draft.weightKg} onChange={(value) => set("weightKg", value)} />
            <p className="text-sm text-muted sm:col-span-2">BMI ước tính: <strong className="text-strong">{bmi(draft).toFixed(1)}</strong>. Với BMI ≥ {BMI_SCOPE_MIN}, hệ thống ưu tiên mục tiêu quản lý cân nặng; dưới {BMI_SCOPE_MIN} công thức vẫn được tạo và điều chỉnh năng lượng phù hợp thể trạng.</p>
          </div>
        )}
        {step === 1 && (
          <div className="space-y-5">
            <TagEditor label="Dị ứng (5 nhóm chính)" help="Chọn các nhóm bạn bị dị ứng. Chỉ để trống khi bạn không có dị ứng thực phẩm nào." values={draft.allergies} onChange={(value) => set("allergies", value)} suggestions={[...ALLERGY_GROUPS]} />
            {hasProduceAllergy && (
              <p className="rounded-xl border border-yellow-line bg-yellow-soft px-3.5 py-2.5 text-xs leading-5 text-yellow-text">
                Bạn đã chọn nhóm Trái cây / Rau củ: hãy ghi rõ tên trái cây/rau cụ thể bị dị ứng vào mục Ghi chú sức khỏe bên dưới hoặc chọn ở bước Nguyên liệu không thích để AI tránh dùng.
              </p>
            )}
            <Field label="Ghi chú sức khỏe" help="Kết quả có ghi chú hoặc chưa xác nhận sẽ được đánh dấu cần xem xét. Đây không phải chẩn đoán.">
              {(id, helpId) => <textarea id={id} aria-describedby={helpId} className="field min-h-28" value={draft.notes} onChange={(event) => set("notes", event.target.value)} placeholder="Ví dụ: cần theo dõi đường huyết, dị ứng kiwi..." />}
            </Field>
          </div>
        )}
        {step === 2 && (
          <div className="space-y-5">
            <TagEditor label="Khẩu vị yêu thích" help="Chọn hương vị bạn thích để AI ưu tiên phối hợp công thức phù hợp vị giác." values={tasteValues} onChange={setTastes} suggestions={[...TASTE_PREFERENCES]} />
            <MultiCombobox
              label="Nguyên liệu yêu thích (tùy chọn)"
              help="Chọn nhiều trái cây hoặc nguyên liệu bạn muốn ưu tiên. Có thể bỏ trống để AI tự đề xuất theo hồ sơ."
              placeholder="Tìm nguyên liệu bạn thích (ví dụ: ổi, xoài, yến mạch)..."
              options={ingredientOptions.filter((option) => !draft.dislikes.includes(option.value))}
              values={favoriteIngredients}
              onChange={setFavoriteIngredients}
              status={catalog.length > 0 ? "ready" : catalogStatus}
              onRetry={onRetryCatalog}
            />
            <MultiCombobox
              label="Nguyên liệu không thích"
              help="Các nguyên liệu chọn ở đây sẽ được loại khỏi công thức AI đề xuất."
              placeholder="Tìm nguyên liệu không thích (ví dụ: chuối, bơ, rau bina)..."
              options={ingredientOptions.filter((option) => !favoriteIngredients.includes(option.value))}
              values={draft.dislikes}
              onChange={(value) => set("dislikes", value)}
              status={catalog.length > 0 ? "ready" : catalogStatus}
              onRetry={onRetryCatalog}
            />
            <div>
              <SelectField label="Quê quán" required help="Bắt buộc chọn (đủ 63 tỉnh/thành Việt Nam); khu vực này được ưu tiên khi gợi ý nguyên liệu đang mùa." value={draft.hometown}
                options={VIETNAM_PROVINCES} onChange={(value) => set("hometown", value)} />
              {!draft.hometown.trim() && (
                <p className="mt-1.5 text-xs font-medium text-coral-strong" role="status">Vui lòng chọn quê quán để tiếp tục.</p>
              )}
            </div>
          </div>
        )}
        {step === 3 && (
          <dl className="space-y-3">
            <ReviewRow label="Cơ thể" value={profileSummary(draft)} />
            <ReviewRow label="Dị ứng" value={draft.allergies.join(", ") || "Không có / Chưa xác nhận"} />
            <ReviewRow label="Khẩu vị" value={tasteValues.join(", ") || "Chưa chọn"} />
            <ReviewRow label="Nguyên liệu yêu thích" value={favoriteIngredients.join(", ") || "Để AI tự đề xuất"} />
            <ReviewRow label="Không thích" value={draft.dislikes.join(", ") || "Không có"} />
            <ReviewRow label="Quê quán" value={draft.hometown} />
            <ReviewRow label="Ghi chú" value={draft.notes || "Không có"} />
          </dl>
        )}
      </div>

      <div className="flex flex-col-reverse gap-3 border-t border-line p-5 sm:flex-row sm:justify-between sm:p-6">
        {step === 0
          ? (onboarding ? <span /> : <Button onClick={cancel}>Hủy</Button>)
          : <Button onClick={() => setStep(step - 1)}><Icon name="chevronLeft" className="size-4" />Quay lại</Button>}
        <Button variant="primary" disabled={!canContinue} onClick={() => last ? save(draft) : setStep(step + 1)}>{last ? "Lưu hồ sơ" : "Tiếp tục"}</Button>
      </div>
    </section>
  );
}

function TagEditor({ label, values, onChange, suggestions, help }: { label: string; values: string[]; onChange: (values: string[]) => void; suggestions: string[]; help?: string }) {
  const toggle = (item: string) => onChange(values.includes(item) ? values.filter((value) => value !== item) : [...values, item]);
  return (
    <fieldset>
      <legend className="text-sm font-semibold text-strong">{label}</legend>
      {help && <p className="mt-1 text-xs text-muted">{help}</p>}
      <div className="mt-3 flex flex-wrap gap-2">
        {suggestions.map((item) => {
          const on = values.includes(item);
          return <button type="button" key={item} aria-pressed={on} onClick={() => toggle(item)} className={`inline-flex items-center gap-1.5 rounded-lg border px-3 py-2 text-sm transition ${on ? "border-brand bg-orange-soft text-action" : "border-line bg-card hover:border-peach"}`}><Icon name={on ? "check" : "plus"} className="size-4" />{item}</button>;
        })}
      </div>
    </fieldset>
  );
}

function ReviewRow({ label, value }: { label: string; value: string }) {
  return <div className="rounded-xl border border-line bg-cream p-4"><dt className="text-xs font-semibold uppercase tracking-wide text-muted">{label}</dt><dd className="mt-1 text-sm font-semibold text-strong">{value}</dd></div>;
}
