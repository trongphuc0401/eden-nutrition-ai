import type { MetadataRoute } from "next";

export default function manifest(): MetadataRoute.Manifest {
  return {
    name: "Eden Nutrition | Công thức sinh tố AI",
    short_name: "Eden Nutrition",
    description: "Chọn trái cây Việt đang vào mùa, Eden Nutrition tạo công thức sinh tố theo hồ sơ của bạn, tính dinh dưỡng theo mức khuyến nghị và xuất báo cáo PDF.",
    start_url: "/",
    display: "standalone",
    background_color: "#fff7ea",
    theme_color: "#fff7ea",
    icons: [
      { src: "/icon-192.png", sizes: "192x192", type: "image/png", purpose: "any" },
      { src: "/icon-512.png", sizes: "512x512", type: "image/png", purpose: "any" },
      { src: "/icon-maskable-512.png", sizes: "512x512", type: "image/png", purpose: "maskable" },
    ],
  };
}
