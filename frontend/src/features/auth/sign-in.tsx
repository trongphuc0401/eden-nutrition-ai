"use client";

import { useState, type FormEvent } from "react";
import Link from "next/link";
import { Logo } from "@/components/brand/logo";
import { Button, buttonClass } from "@/components/ui/button";
import { ContentImage } from "@/components/ui/content-image";
import { Field } from "@/components/ui/field";
import { Icon } from "@/components/ui/icon";
import { googleLoginUrl, loginWithPassword, registerWithPassword } from "@/lib/api";
import type { SessionUser } from "@/lib/types";

type AuthMode = "login" | "register";

const USERNAME_PATTERN = /^[a-zA-Z0-9._-]{3,64}$/;

function GoogleMark() {
  return (
    <svg viewBox="0 0 24 24" className="size-5 rounded-full bg-white p-0.5" aria-hidden="true">
      <path fill="#4285F4" d="M22.6 12.2c0-.8-.1-1.5-.2-2.2H12v4.2h5.9a5 5 0 0 1-2.2 3.3v2.7h3.6c2-1.9 3.3-4.7 3.3-8z" />
      <path fill="#34A853" d="M12 23c3 0 5.5-1 7.3-2.7l-3.6-2.8c-1 .7-2.2 1.1-3.7 1.1-2.9 0-5.3-1.9-6.2-4.5H2.1v2.8A11 11 0 0 0 12 23z" />
      <path fill="#FBBC05" d="M5.8 14.1a6.6 6.6 0 0 1 0-4.2V7.1H2.1a11 11 0 0 0 0 9.8z" />
      <path fill="#EA4335" d="M12 5.4c1.6 0 3.1.6 4.2 1.7l3.2-3.2A11 11 0 0 0 2.1 7.1l3.7 2.8C6.7 7.3 9.1 5.4 12 5.4z" />
    </svg>
  );
}

export function SignIn({
  checking,
  googleEnabled = true,
  onAuthenticated,
}: {
  checking: boolean;
  googleEnabled?: boolean;
  onAuthenticated: (user: SessionUser, mode: AuthMode) => void;
}) {
  const [mode, setMode] = useState<AuthMode>("login");
  const [account, setAccount] = useState("");
  const [username, setUsername] = useState("");
  const [name, setName] = useState("");
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [confirmPassword, setConfirmPassword] = useState("");
  const [showPassword, setShowPassword] = useState(false);
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const switchMode = (next: AuthMode) => {
    if (submitting) return;
    setMode(next);
    setError(null);
    setPassword("");
    setConfirmPassword("");
  };

  const handleSubmit = async (event: FormEvent) => {
    event.preventDefault();
    if (submitting) return;
    setError(null);

    if (mode === "login") {
      if (!account.trim() || !password) {
        setError("Vui lòng nhập đầy đủ tài khoản và mật khẩu.");
        return;
      }
      setSubmitting(true);
      try {
        const user = await loginWithPassword({ account: account.trim(), password });
        onAuthenticated(user, "login");
      } catch (err) {
        setError(err instanceof Error ? err.message : "Đăng nhập chưa thành công. Vui lòng thử lại.");
      } finally {
        setSubmitting(false);
      }
      return;
    }

    const cleanUsername = username.trim().toLowerCase();
    const cleanEmail = email.trim();
    if (!USERNAME_PATTERN.test(cleanUsername)) {
      setError("Tên tài khoản cần từ 3–64 ký tự và chỉ gồm chữ cái không dấu, số, dấu chấm (.), gạch dưới (_) hoặc gạch ngang (-).");
      return;
    }
    if (cleanEmail && !/^[^@\s]+@[^@\s]+\.[^@\s]+$/.test(cleanEmail)) {
      setError("Email chưa đúng định dạng.");
      return;
    }
    if (password.length < 6) {
      setError("Mật khẩu cần có ít nhất 6 ký tự.");
      return;
    }
    if (password !== confirmPassword) {
      setError("Mật khẩu xác nhận chưa khớp.");
      return;
    }

    setSubmitting(true);
    try {
      const user = await registerWithPassword({
        username: cleanUsername,
        email: cleanEmail || undefined,
        name: name.trim() || undefined,
        password,
      });
      onAuthenticated(user, "register");
    } catch (err) {
      setError(err instanceof Error ? err.message : "Không thể tạo tài khoản. Vui lòng thử lại.");
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <main className="grid min-h-dvh place-items-center bg-cream p-4">
      <section className="grid w-full max-w-5xl overflow-hidden rounded-[28px] border border-line bg-card shadow-card md:grid-cols-[1.1fr_.9fr]">
        <div className="p-6 sm:p-10">
          <Logo subtitle={false} />
          <p className="mt-8 text-sm font-semibold tracking-wide text-action">AI WELLNESS</p>
          <h1 className="mt-2 max-w-lg text-3xl font-semibold leading-tight text-strong sm:text-4xl">Bắt đầu một thói quen tươi mới.</h1>
          <p className="mt-3 max-w-lg text-sm leading-6 text-muted sm:text-base">Tạo công thức sinh tố phù hợp với hồ sơ sức khỏe, nguyên liệu bạn chọn và vùng đang sống.</p>

          {checking ? (
            <p className={buttonClass({ className: "mt-8 w-full sm:w-auto" })} role="status" aria-live="polite">
              <span className="size-2 animate-pulse rounded-full bg-brand" />Đang kiểm tra phiên đăng nhập…
            </p>
          ) : (
            <div className="mt-6 max-w-md space-y-5">
              <div className="grid grid-cols-2 gap-1 rounded-xl border border-line bg-cream p-1" role="tablist" aria-label="Phương thức xác thực">
                <button
                  type="button"
                  role="tab"
                  aria-selected={mode === "login"}
                  onClick={() => switchMode("login")}
                  className={`min-h-10 rounded-lg px-3 text-sm font-semibold transition ${mode === "login" ? "bg-card text-action shadow-bar" : "text-muted hover:text-ink"}`}
                >
                  Đăng nhập
                </button>
                <button
                  type="button"
                  role="tab"
                  aria-selected={mode === "register"}
                  onClick={() => switchMode("register")}
                  className={`min-h-10 rounded-lg px-3 text-sm font-semibold transition ${mode === "register" ? "bg-card text-action shadow-bar" : "text-muted hover:text-ink"}`}
                >
                  Đăng ký
                </button>
              </div>

              {error && (
                <p role="alert" className="rounded-xl border border-coral-line bg-coral-soft px-3.5 py-2.5 text-sm font-medium text-coral-strong">
                  {error}
                </p>
              )}

              <form onSubmit={handleSubmit} className="space-y-4" noValidate>
                {mode === "login" ? (
                  <Field label="Tài khoản hoặc email">
                    {(id) => (
                      <input
                        id={id}
                        className="field"
                        type="text"
                        autoComplete="username"
                        placeholder="vd: minhanh hoặc minhanh@email.com"
                        value={account}
                        disabled={submitting}
                        onChange={(event) => { setAccount(event.target.value); setError(null); }}
                      />
                    )}
                  </Field>
                ) : (
                  <>
                    <Field label="Tên tài khoản" help="Từ 3–64 ký tự: chữ cái không dấu, số, dấu chấm (.), _ hoặc -">
                      {(id, helpId) => (
                        <input
                          id={id}
                          aria-describedby={helpId}
                          className="field"
                          type="text"
                          autoComplete="username"
                          placeholder="vd: minhanh"
                          value={username}
                          disabled={submitting}
                          onChange={(event) => { setUsername(event.target.value); setError(null); }}
                        />
                      )}
                    </Field>
                    <div className="grid gap-4 sm:grid-cols-2">
                      <Field label="Tên hiển thị (tuỳ chọn)">
                        {(id) => (
                          <input
                            id={id}
                            className="field"
                            type="text"
                            autoComplete="name"
                            placeholder="vd: Minh Anh"
                            value={name}
                            disabled={submitting}
                            onChange={(event) => { setName(event.target.value); setError(null); }}
                          />
                        )}
                      </Field>
                      <Field label="Email (tuỳ chọn)">
                        {(id) => (
                          <input
                            id={id}
                            className="field"
                            type="email"
                            autoComplete="email"
                            placeholder="vd: minhanh@email.com"
                            value={email}
                            disabled={submitting}
                            onChange={(event) => { setEmail(event.target.value); setError(null); }}
                          />
                        )}
                      </Field>
                    </div>
                  </>
                )}

                <Field label="Mật khẩu" help={mode === "register" ? "Tối thiểu 6 ký tự" : undefined}>
                  {(id, helpId) => (
                    <div className="relative">
                      <input
                        id={id}
                        aria-describedby={helpId}
                        className="field pr-11"
                        type={showPassword ? "text" : "password"}
                        autoComplete={mode === "login" ? "current-password" : "new-password"}
                        placeholder="Nhập mật khẩu"
                        value={password}
                        disabled={submitting}
                        onChange={(event) => { setPassword(event.target.value); setError(null); }}
                      />
                      <button
                        type="button"
                        onClick={() => setShowPassword((prev) => !prev)}
                        aria-label={showPassword ? "Ẩn mật khẩu" : "Hiện mật khẩu"}
                        aria-pressed={showPassword}
                        className="absolute right-2 top-1/2 grid size-9 -translate-y-1/2 place-items-center rounded-lg text-muted transition hover:bg-orange-soft hover:text-ink"
                      >
                        <Icon name={showPassword ? "eyeOff" : "eye"} className="size-4" />
                      </button>
                    </div>
                  )}
                </Field>

                {mode === "register" && (
                  <Field label="Xác nhận mật khẩu">
                    {(id) => (
                      <input
                        id={id}
                        className="field"
                        type={showPassword ? "text" : "password"}
                        autoComplete="new-password"
                        placeholder="Nhập lại mật khẩu"
                        value={confirmPassword}
                        disabled={submitting}
                        onChange={(event) => { setConfirmPassword(event.target.value); setError(null); }}
                      />
                    )}
                  </Field>
                )}

                <Button type="submit" variant="primary" className="w-full" disabled={submitting}>
                  <Icon name="lock" className="size-4" />
                  {submitting
                    ? (mode === "login" ? "Đang đăng nhập…" : "Đang tạo tài khoản…")
                    : (mode === "login" ? "Đăng nhập" : "Tạo tài khoản")}
                </Button>
              </form>

              {googleEnabled && (
                <>
                  <div className="flex items-center gap-3 text-xs font-medium text-muted">
                    <span className="h-px flex-1 bg-line" />
                    <span>Hoặc</span>
                    <span className="h-px flex-1 bg-line" />
                  </div>
                  <a className={buttonClass({ variant: "secondary", className: "w-full" })} href={googleLoginUrl}>
                    <GoogleMark />Tiếp tục với Google
                  </a>
                </>
              )}
              <p className="text-xs leading-5 text-muted">Thông tin tài khoản được dùng để lưu riêng hồ sơ, lịch sử trò chuyện và báo cáo dinh dưỡng của bạn. Xem <Link href="/privacy" className="font-semibold text-action underline underline-offset-2">chính sách quyền riêng tư</Link>.</p>
            </div>
          )}
        </div>
        <div className="relative hidden min-h-72 overflow-hidden bg-orange-soft md:flex md:flex-col md:justify-end" aria-hidden="true">
          <ContentImage name="signInHero" priority sizes="(min-width: 768px) 45vw, 100vw" className="absolute inset-0 size-full object-cover object-top" />
          <div className="pointer-events-none absolute inset-x-0 bottom-0 h-56 bg-gradient-to-t from-orange-soft via-orange-soft/80 to-transparent" />
          <div className="relative z-10 m-8 rounded-card border border-white/90 bg-white/92 p-5 shadow-card backdrop-blur-sm">
            <span className="grid size-11 place-items-center rounded-2xl bg-orange-soft text-green-text"><Icon name="leaf" className="size-5" /></span>
            <p className="mt-3 text-lg font-semibold text-strong">Nguyên liệu bạn chọn</p>
            <p className="mt-1.5 text-sm leading-6 text-muted">Rõ nguồn gốc, rõ ngữ cảnh và luôn có quyền điều chỉnh trước khi tạo.</p>
          </div>
        </div>
      </section>
    </main>
  );
}
