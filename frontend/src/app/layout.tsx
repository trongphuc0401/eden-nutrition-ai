import type { Metadata, Viewport } from "next";
import localFont from "next/font/local";
import "./globals.css";

const svnMont = localFont({
  src: [
    { path: "./fonts/SVN-Mont-Light.ttf", weight: "300", style: "normal" },
    { path: "./fonts/SVN-Mont-LightItalic.ttf", weight: "300", style: "italic" },
    { path: "./fonts/SVN-Mont-Regular.ttf", weight: "400 500", style: "normal" },
    { path: "./fonts/SVN-Mont-Italic.ttf", weight: "400 500", style: "italic" },
    { path: "./fonts/SVN-Mont-SemiBold.ttf", weight: "600 700", style: "normal" },
    { path: "./fonts/SVN-Mont-SemiBoldItalic.ttf", weight: "600 700", style: "italic" },
    { path: "./fonts/SVN-Mont-Heavy.ttf", weight: "800 900", style: "normal" },
    { path: "./fonts/SVN-Mont-HeavyItalic.ttf", weight: "800 900", style: "italic" },
  ],
  variable: "--font-ui",
  display: "swap",
});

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

export const viewport: Viewport = { themeColor: "#fff7ea" };

export default function RootLayout({ children }: Readonly<{ children: React.ReactNode }>) {
  return <html lang="vi" className={svnMont.variable} suppressHydrationWarning><body suppressHydrationWarning>{children}</body></html>;
}
