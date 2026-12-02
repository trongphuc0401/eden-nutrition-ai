"use client";

import { useState, type FormEvent } from "react";
import { Button } from "@/components/ui/button";
import { Field } from "@/components/ui/field";
import { Icon } from "@/components/ui/icon";
import { Modal } from "@/components/ui/modal";
import { changePassword, deleteAccount, updateAccount } from "@/lib/api";
import type { SessionUser } from "@/lib/types";

export function AccountSecurityModal({
  open,
  user,
  onClose,
  onUpdated,
  onSuccess,
  onDeleted,
}: {
  open: boolean;
  user: SessionUser;
  onClose: () => void;
  onUpdated: (user: SessionUser) => void;
  onSuccess: (message: string) => void;
  /** called after the account and all its data were deleted on the server */
  onDeleted: () => void;
}) {
  const [name, setName] = useState(user.name ?? "");
  const [email, setEmail] = useState(user.email ?? "");
  const [currentPassword, setCurrentPassword] = useState("");
  const [newPassword, setNewPassword] = useState("");
  const [confirmPassword, setConfirmPassword] = useState("");
  const [savingProfile, setSavingProfile] = useState(false);
  const [savingPassword, setSavingPassword] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const [deleteStep, setDeleteStep] = useState(false);
  const [deleteConfirm, setDeleteConfirm] = useState("");
  const [deletePassword, setDeletePassword] = useState("");
  const [deleting, setDeleting] = useState(false);
  const [deleteError, setDeleteError] = useState<string | null>(null);

  const hasPassword = Boolean(user.has_password);
  const deleteReady = deleteConfirm.trim().toUpperCase() === "XOA" && (!hasPassword || deletePassword.length > 0);

  const handleDelete = async (event: FormEvent) => {
    event.preventDefault();
    if (!deleteReady || deleting) return;
    setDeleting(true);
    setDeleteError(null);
    try {
      await deleteAccount({ confirm: deleteConfirm.trim(), password: hasPassword ? deletePassword : undefined });
      onDeleted();
    } catch (err) {
      setDeleteError(err instanceof Error ? `${err.message} Tài khoản chưa bị xóa.` : "Chưa xóa được tài khoản. Dữ liệu của bạn vẫn còn nguyên, hãy thử lại.");
    } finally {
      setDeleting(false);
    }
  };

  const handleSaveAccount = async (event: FormEvent) => {
    event.preventDefault();
    if (savingProfile) return;
    setError(null);
    setSavingProfile(true);
    try {
      const updated = await updateAccount({
        name: name.trim(),
        email: email.trim() || undefined,
      });
      onUpdated(updated);
      onSuccess("Đã cập nhật thông tin tài khoản.");
    } catch (err) {
      setError(err instanceof Error ? err.message : "Không thể cập nhật tài khoản.");
    } finally {
      setSavingProfile(false);
    }
  };

  const handleSavePassword = async (event: FormEvent) => {
    event.preventDefault();
    if (savingPassword) return;
    setError(null);
    if (hasPassword && !currentPassword) {
      setError("Vui lòng nhập mật khẩu hiện tại.");
      return;
    }
    if (newPassword.length < 6) {
      setError("Mật khẩu mới cần có ít nhất 6 ký tự.");
      return;
    }
    if (newPassword !== confirmPassword) {
      setError("Mật khẩu xác nhận chưa khớp.");
      return;
    }
    setSavingPassword(true);
    try {
      const updated = await changePassword({
        current_password: hasPassword ? currentPassword : undefined,
        new_password: newPassword,
      });
      onUpdated(updated);
      setCurrentPassword("");
      setNewPassword("");
      setConfirmPassword("");
      onSuccess(hasPassword ? "Đã đổi mật khẩu." : "Đã thiết lập mật khẩu đăng nhập.");
      onClose();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Không thể cập nhật mật khẩu.");
    } finally {
      setSavingPassword(false);
    }
  };

  return (
    <Modal open={open} onClose={onClose} labelledBy="account-modal-title" panelClassName="p-6 sm:p-8">
      <div className="flex items-start justify-between gap-4 border-b border-line pb-4">
        <div>
          <h2 id="account-modal-title" className="text-xl font-semibold text-strong">Tài khoản &amp; mật khẩu</h2>
          <p className="mt-1 text-sm text-muted">
            {user.username ? `Tên tài khoản: @${user.username}` : "Quản lý thông tin đăng nhập của bạn."}
          </p>
        </div>
        <Button variant="ghost" icon size="sm" onClick={onClose} aria-label="Đóng">
          <Icon name="close" className="size-4" />
        </Button>
      </div>

      {error && (
        <p role="alert" className="mt-4 rounded-xl border border-coral-line bg-coral-soft px-3.5 py-2.5 text-sm font-medium text-coral-strong">
          {error}
        </p>
      )}

      <div className="mt-6 space-y-6">
        <form onSubmit={handleSaveAccount} className="space-y-4 rounded-card border border-line bg-warm p-4 sm:p-5">
          <h3 className="text-base font-semibold text-strong">Thông tin cơ bản</h3>
          <div className="grid gap-4 sm:grid-cols-2">
            <Field label="Tên hiển thị">
              {(id) => (
                <input
                  id={id}
                  data-autofocus
                  className="field"
                  type="text"
                  value={name}
                  disabled={savingProfile}
                  onChange={(event) => { setName(event.target.value); setError(null); }}
                />
              )}
            </Field>
            <Field label="Email">
              {(id) => (
                <input
                  id={id}
                  className="field"
                  type="email"
                  value={email}
                  disabled={savingProfile}
                  onChange={(event) => { setEmail(event.target.value); setError(null); }}
                />
              )}
            </Field>
          </div>
          <div className="flex justify-end">
            <Button type="submit" disabled={savingProfile}>
              {savingProfile ? "Đang lưu…" : "Lưu thông tin"}
            </Button>
          </div>
        </form>

        <form onSubmit={handleSavePassword} className="space-y-4 rounded-card border border-line bg-card p-4 sm:p-5">
          <h3 className="text-base font-semibold text-strong">{hasPassword ? "Đổi mật khẩu" : "Thiết lập mật khẩu"}</h3>
          {hasPassword && (
            <Field label="Mật khẩu hiện tại">
              {(id) => (
                <input
                  id={id}
                  className="field"
                  type="password"
                  autoComplete="current-password"
                  value={currentPassword}
                  disabled={savingPassword}
                  onChange={(event) => { setCurrentPassword(event.target.value); setError(null); }}
                />
              )}
            </Field>
          )}
          <div className="grid gap-4 sm:grid-cols-2">
            <Field label="Mật khẩu mới" help="Tối thiểu 6 ký tự">
              {(id, helpId) => (
                <input
                  id={id}
                  aria-describedby={helpId}
                  className="field"
                  type="password"
                  autoComplete="new-password"
                  value={newPassword}
                  disabled={savingPassword}
                  onChange={(event) => { setNewPassword(event.target.value); setError(null); }}
                />
              )}
            </Field>
            <Field label="Xác nhận mật khẩu mới">
              {(id) => (
                <input
                  id={id}
                  className="field"
                  type="password"
                  autoComplete="new-password"
                  value={confirmPassword}
                  disabled={savingPassword}
                  onChange={(event) => { setConfirmPassword(event.target.value); setError(null); }}
                />
              )}
            </Field>
          </div>
          <div className="flex justify-end gap-2">
            <Button variant="ghost" onClick={onClose} disabled={savingPassword}>Hủy</Button>
            <Button type="submit" variant="primary" disabled={savingPassword}>
              {savingPassword ? "Đang cập nhật…" : (hasPassword ? "Đổi mật khẩu" : "Lưu mật khẩu")}
            </Button>
          </div>
        </form>

        <section aria-labelledby="delete-account-title" className="space-y-4 rounded-card border border-coral-line bg-coral-soft p-4 sm:p-5">
          <div>
            <h3 id="delete-account-title" className="text-base font-semibold text-coral-strong">Xóa tài khoản và dữ liệu</h3>
            <p className="mt-1 text-sm leading-6 text-ink">
              Xóa vĩnh viễn tài khoản, hồ sơ sức khỏe, lịch sử chat, báo cáo và file PDF. Thao tác này rút lại sự đồng ý xử lý dữ liệu và <strong>không thể hoàn tác</strong>.
            </p>
          </div>
          {!deleteStep ? (
            <div className="flex justify-end">
              <Button variant="secondary" onClick={() => setDeleteStep(true)}>
                <Icon name="trash" className="size-4" />Tôi muốn xóa tài khoản
              </Button>
            </div>
          ) : (
            <form onSubmit={handleDelete} className="space-y-4">
              <Field label="Nhập XOA để xác nhận" help="Viết hoa hoặc thường đều được.">
                {(id, helpId) => (
                  <input id={id} aria-describedby={helpId} className="field" type="text" autoComplete="off" value={deleteConfirm}
                    disabled={deleting} data-autofocus onChange={(event) => { setDeleteConfirm(event.target.value); setDeleteError(null); }} />
                )}
              </Field>
              {hasPassword && (
                <Field label="Mật khẩu hiện tại">
                  {(id) => (
                    <input id={id} className="field" type="password" autoComplete="current-password" value={deletePassword}
                      disabled={deleting} onChange={(event) => { setDeletePassword(event.target.value); setDeleteError(null); }} />
                  )}
                </Field>
              )}
              {deleteError && <p role="alert" className="rounded-xl border border-coral-line bg-card px-3.5 py-2.5 text-sm font-medium text-coral-strong">{deleteError}</p>}
              <div className="flex flex-col-reverse gap-2 sm:flex-row sm:justify-end">
                <Button variant="ghost" disabled={deleting} onClick={() => { setDeleteStep(false); setDeleteConfirm(""); setDeletePassword(""); setDeleteError(null); }}>Giữ tài khoản</Button>
                <Button type="submit" variant="destructive" disabled={!deleteReady || deleting}>
                  {deleting ? "Đang xóa dữ liệu…" : "Xóa vĩnh viễn"}
                </Button>
              </div>
            </form>
          )}
        </section>
      </div>
    </Modal>
  );
}
