import type { Metadata, Viewport } from "next";
import { Poppins } from "next/font/google";
import "./globals.css";

const poppins = Poppins({ subsets: ["latin", "latin-ext"], weight: ["400", "500", "600", "700"], variable: "--font-ui" });

export const metadata: Metadata = {
  metadataBase: new URL(process.env.NEXT_PUBLIC_SITE_URL ?? "http://localhost:3000"),
  title: { default: "Eden Nutrition | Công thức sinh tố AI theo hồ sơ sức khỏe", template: "%s | Eden Nutrition" },
  description: "Chọn trái cây Việt đang vào mùa, Eden Nutrition tạo công thức sinh tố theo hồ sơ của bạn, tính dinh dưỡng theo mức khuyến nghị và xuất báo cáo PDF.",
  applicationName: "Eden Nutrition",
  keywords: [
    "công thức sinh tố theo hồ sơ sức khỏe",
    "sinh tố trái cây Việt theo mùa",
    "tính dinh dưỡng ly sinh tố",
    "trợ lý dinh dưỡng AI tiếng Việt",
    "lịch mùa vụ trái cây Việt Nam",
    "báo cáo dinh dưỡng PDF",
    "Eden Nutrition",
  ],
  openGraph: {
    type: "website",
    locale: "vi_VN",
    siteName: "Eden Nutrition",
    title: "Eden Nutrition – Vườn trái cây Việt, trong một ly hợp với bạn",
    description: "Chọn trái cây Việt đang vào mùa, Eden Nutrition tạo công thức sinh tố theo hồ sơ của bạn, tính dinh dưỡng theo mức khuyến nghị và xuất báo cáo PDF.",
  },
  // The app itself sits behind sign-in; only the public pages (/privacy) are worth indexing.
  robots: { index: true, follow: true },
};

export const viewport: Viewport = { themeColor: "#fffdf5" };

export default function RootLayout({ children }: Readonly<{ children: React.ReactNode }>) {
  return <html lang="vi" className={poppins.variable} suppressHydrationWarning><body suppressHydrationWarning>{children}</body></html>;
}
