"use client";

import { useId, useState } from "react";
import { Button } from "@/components/ui/button";
import { Modal } from "@/components/ui/modal";
import { givePrivacyConsent } from "@/lib/api";
import { PrivacyPolicy } from "./privacy-policy";

/**
 * Explicit consent before any health data is collected or processed (Nghị định 13/2023/NĐ-CP, Điều 11).
 * It cannot be dismissed: the only ways out are to accept or to sign out.
 */
export function ConsentGate({ open, version, onAccepted, onDecline }: {
  open: boolean; version: string; onAccepted: () => void; onDecline: () => void;
}) {
  const titleId = useId();
  const checkId = useId();
  const [checked, setChecked] = useState(false);
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const accept = async () => {
    if (!checked || saving) return;
    setSaving(true);
    setError(null);
    try {
      await givePrivacyConsent(version);
      onAccepted();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Chưa lưu được lựa chọn. Vui lòng thử lại.");
    } finally {
      setSaving(false);
    }
  };

  return (
    <Modal open={open} onClose={() => { /* consent is required: closing is not a choice */ }} labelledBy={titleId} panelClassName="flex flex-col p-0">
      <header className="border-b border-line p-6 pb-4 sm:p-8 sm:pb-5">
        <p className="text-sm font-semibold text-action">Trước khi bắt đầu</p>
        <h2 id={titleId} className="mt-1 text-xl font-semibold text-strong">Đồng ý xử lý dữ liệu sức khỏe</h2>
        <p className="mt-2 text-sm leading-6 text-muted">
          Để gợi ý sinh tố phù hợp, Eden Nutrition cần dùng hồ sơ sức khỏe của bạn — đây là dữ liệu cá nhân nhạy cảm. Vui lòng đọc và xác nhận.
        </p>
      </header>
      <div className="max-h-[45dvh] overflow-y-auto bg-warm px-6 py-5 sm:px-8" tabIndex={0} aria-label="Nội dung chính sách quyền riêng tư">
        <PrivacyPolicy headingLevel={3} />
      </div>
      <footer className="space-y-4 border-t border-line p-6 pt-4 sm:p-8 sm:pt-5">
        <div className="flex items-start gap-3">
          <input id={checkId} type="checkbox" className="mt-1 size-5 shrink-0 accent-[var(--color-action)]" checked={checked}
            onChange={(event) => { setChecked(event.target.checked); setError(null); }} data-autofocus />
          <label htmlFor={checkId} className="text-sm leading-6 text-ink">
            Tôi đã đọc chính sách và đồng ý để Eden Nutrition xử lý dữ liệu sức khỏe của tôi cho mục đích gợi ý dinh dưỡng, kể cả gửi phần dữ liệu tối thiểu tới nhà cung cấp AI ở nước ngoài.
          </label>
        </div>
        {error && <p role="alert" className="rounded-xl border border-coral-line bg-coral-soft px-3.5 py-2.5 text-sm font-medium text-coral-strong">{error}</p>}
        <div className="flex flex-col-reverse gap-2 sm:flex-row sm:justify-end">
          <Button variant="ghost" onClick={onDecline} disabled={saving}>Không đồng ý và đăng xuất</Button>
          <Button variant="primary" onClick={() => void accept()} disabled={!checked || saving} aria-describedby={checked ? undefined : checkId}>
            {saving ? "Đang lưu lựa chọn…" : "Đồng ý và tiếp tục"}
          </Button>
        </div>
      </footer>
    </Modal>
  );
}
