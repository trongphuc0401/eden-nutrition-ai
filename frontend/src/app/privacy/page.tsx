import type { Metadata } from "next";
import Link from "next/link";
import { Logo } from "@/components/brand/logo";
import { buttonClass } from "@/components/ui/button";
import { PrivacyPolicy } from "@/features/privacy/privacy-policy";

export const metadata: Metadata = {
  title: "Chính sách quyền riêng tư | Fresh Citrus",
  description: "Cách Fresh Citrus thu thập, sử dụng và bảo vệ dữ liệu sức khỏe của bạn.",
};

export default function PrivacyPage() {
  return (
    <main className="min-h-dvh bg-cream px-4 py-8 sm:px-6 sm:py-12">
      <article className="soft-card mx-auto max-w-3xl p-6 sm:p-10">
        <header className="flex flex-col gap-4 border-b border-line pb-6 sm:flex-row sm:items-center sm:justify-between">
          <Logo />
          <Link href="/" className={buttonClass({ size: "sm" })}>Quay lại ứng dụng</Link>
        </header>
        <h1 className="mt-6 text-2xl font-semibold text-strong sm:text-3xl">Chính sách quyền riêng tư</h1>
        <p className="mt-3 leading-7 text-muted">
          Hồ sơ sức khỏe là dữ liệu cá nhân nhạy cảm theo Nghị định 13/2023/NĐ-CP. Trang này giải thích dữ liệu nào được dùng, để làm gì và bạn kiểm soát nó như thế nào.
        </p>
        <div className="mt-8"><PrivacyPolicy /></div>
      </article>
    </main>
  );
}
