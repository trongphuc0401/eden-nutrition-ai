# Ảnh nội dung

Các ảnh `.webp` trong thư mục này đã được tối ưu (< 60 KB) theo bộ nhận diện Fresh Citrus. Để thay bằng ảnh khác:

1. Đặt ảnh vào thư mục này, ví dụ `report-cover.webp`.
2. Đổi `src` tương ứng trong `src/lib/images.ts`.
3. Giữ đúng tỉ lệ khung để bố cục không bị lệch.

| Khung | File | Tỉ lệ | Hiển thị ở |
|---|---|---|---|
| `reportCover` | `report-cover.webp` | 12:5 (1200×500) | Đầu báo cáo công thức |
| `emptyHistory` | `empty-history.webp` | 3:2 (960×640) | Trang Lịch sử khi chưa có dữ liệu |
| `emptySaved` | `empty-saved.webp` | 3:2 (960×640) | Trang Công thức đã lưu khi chưa có dữ liệu |
| `processing` | `processing.webp` | 3:2 (960×640) | Khung AI đang tạo báo cáo |
| `signInHero` | `signin-hero.webp` | 1:1 (880×880) | Khung minh họa trang Đăng nhập / Đăng ký |

Ảnh chụp nên nén dưới 300 KB (WebP/JPG). `next/image` sẽ tự tối ưu kích thước.
