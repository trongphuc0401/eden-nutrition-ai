"use client";

import { useState } from "react";
import { Button } from "@/components/ui/button";
import { Field, NumberField, SelectField } from "@/components/ui/field";
import { Icon } from "@/components/ui/icon";
import { bmi, BMI_SCOPE_MIN, profileSummary } from "@/lib/profile";
import type { Profile } from "@/lib/types";

const STEPS = [
  { title: "Thông tin cơ thể", copy: "Giúp AI tạo công thức phù hợp hơn. Bạn luôn có thể sửa sau." },
  { title: "Dị ứng & ghi chú", copy: "Xác nhận rõ giúp hệ thống không tự suy đoán rủi ro sức khỏe." },
  { title: "Khẩu vị & quê quán", copy: "Dùng để ưu tiên nguyên liệu đang mùa ở khu vực của bạn." },
  { title: "Xem lại hồ sơ", copy: "Kiểm tra lần cuối trước khi lưu." },
];
const toOptions = (values: string[]) => values.map((value) => ({ value, label: value }));

export function ProfileForm({ profile, save, cancel, onboarding }: { profile: Profile; save: (profile: Profile) => void; cancel: () => void; onboarding: boolean }) {
  const [draft, setDraft] = useState(profile);
  const [step, setStep] = useState(0);
  const set = <K extends keyof Profile>(key: K, value: Profile[K]) => setDraft((old) => ({ ...old, [key]: value }));
  const canContinue = step !== 0 || (draft.age >= 18 && draft.heightCm >= 100 && draft.weightKg > 25);
  const last = step === STEPS.length - 1;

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
            <p className="text-sm text-muted sm:col-span-2">BMI ước tính: <strong className="text-strong">{bmi(draft).toFixed(1)}</strong>. Phiên bản thử nghiệm hiện phục vụ người trưởng thành có BMI ≥ {BMI_SCOPE_MIN}.</p>
          </div>
        )}
        {step === 1 && (
          <div className="space-y-5">
            <TagEditor label="Dị ứng" help="Chọn các nhóm bạn bị dị ứng. Chỉ để trống khi bạn chưa chắc." values={draft.allergies} onChange={(value) => set("allergies", value)} suggestions={["Sữa", "Đậu nành", "Hạt"]} />
            <Field label="Ghi chú sức khỏe" help="Kết quả có ghi chú hoặc chưa xác nhận sẽ được đánh dấu cần xem xét. Đây không phải chẩn đoán.">
              {(id, helpId) => <textarea id={id} aria-describedby={helpId} className="field min-h-28" value={draft.notes} onChange={(event) => set("notes", event.target.value)} placeholder="Ví dụ: cần theo dõi đường huyết..." />}
            </Field>
          </div>
        )}
        {step === 2 && (
          <div className="space-y-5">
            <TagEditor label="Nhóm thực phẩm yêu thích" values={draft.preferences} onChange={(value) => set("preferences", value)} suggestions={["Trái cây nhiệt đới Việt Nam", "Nhiều chất xơ", "Ít đường"]} />
            <TagEditor label="Nguyên liệu không thích" values={draft.dislikes} onChange={(value) => set("dislikes", value)} suggestions={["Chuối", "Bơ", "Rau bina"]} />
            <SelectField label="Quê quán" help="Khu vực này được ưu tiên khi gợi ý nguyên liệu đang mùa." value={draft.hometown}
              options={toOptions(["TP. Hồ Chí Minh", "Hà Nội", "Nghệ An", "Cần Thơ", "Đà Nẵng"])} onChange={(value) => set("hometown", value)} />
          </div>
        )}
        {step === 3 && (
          <dl className="space-y-3">
            <ReviewRow label="Cơ thể" value={profileSummary(draft)} />
            <ReviewRow label="Dị ứng" value={draft.allergies.join(", ") || "Chưa xác nhận"} />
            <ReviewRow label="Khẩu vị" value={draft.preferences.join(", ") || "Chưa có"} />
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
