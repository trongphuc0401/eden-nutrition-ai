/**
 * Health-data privacy notice (Nghị định 13/2023/NĐ-CP về bảo vệ dữ liệu cá nhân).
 * Shared by the public /privacy page and the consent step after sign-in, so both always show the same text.
 * Bump PRIVACY_POLICY_VERSION (and the backend's PRIVACY_POLICY_VERSION) whenever this text changes:
 * every user is then asked to consent again.
 */
export const PRIVACY_POLICY_VERSION = "2026-12-06";

export const MEDICAL_DISCLAIMER =
  "Eden Nutrition đưa ra gợi ý dinh dưỡng mang tính tham khảo, không thay thế chẩn đoán, điều trị hay tư vấn của bác sĩ hoặc chuyên gia dinh dưỡng.";

const contact = process.env.NEXT_PUBLIC_PRIVACY_CONTACT;

type Section = { title: string; items: string[] };

const SECTIONS: Section[] = [
  {
    title: "Dữ liệu chúng tôi thu thập",
    items: [
      "Thông tin tài khoản: tên đăng nhập, email, tên hiển thị, ảnh đại diện (khi đăng nhập Google) và mật khẩu đã được băm (không lưu mật khẩu gốc).",
      "Hồ sơ sức khỏe — dữ liệu cá nhân nhạy cảm: tuổi, giới tính, chiều cao, cân nặng, quê quán, dị ứng, nguyên liệu không thích, sở thích ăn uống, mức vận động và ghi chú sức khỏe bạn tự nhập.",
      "Nội dung sử dụng: câu hỏi và câu trả lời trong chat, nguyên liệu đã chọn, công thức và báo cáo PDF được tạo.",
    ],
  },
  {
    title: "Mục đích xử lý",
    items: [
      "Tạo công thức sinh tố và báo cáo dinh dưỡng phù hợp với hồ sơ của bạn.",
      "Loại trừ nguyên liệu gây dị ứng hoặc không phù hợp với ghi chú sức khỏe.",
      "Lưu lịch sử để bạn xem lại; giới hạn tần suất sử dụng để chống lạm dụng.",
      "Chúng tôi không bán dữ liệu, không dùng cho quảng cáo và không chia sẻ cho bên thứ ba ngoài các đơn vị xử lý nêu dưới đây.",
    ],
  },
  {
    title: "Bên xử lý dữ liệu và chuyển dữ liệu ra nước ngoài",
    items: [
      "Máy chủ ứng dụng và cơ sở dữ liệu đặt tại Singapore (Render, Supabase).",
      "Để tạo câu trả lời, hệ thống gửi cho nhà cung cấp mô hình AI bạn chọn (Z.AI hoặc OpenAI) câu hỏi của bạn và phần hồ sơ tối thiểu cần thiết (độ tuổi, chỉ số cơ thể, dị ứng, sở thích). Tên, email và tên đăng nhập không được gửi.",
      "Việc dùng các dịch vụ này là chuyển dữ liệu cá nhân ra nước ngoài; chúng tôi chỉ gửi phần dữ liệu cần cho từng yêu cầu.",
    ],
  },
  {
    title: "Thời gian lưu trữ",
    items: [
      "Dữ liệu được lưu đến khi bạn xóa phiên chat, xóa tài khoản, hoặc rút lại sự đồng ý.",
      "Khi bạn xóa tài khoản, hồ sơ sức khỏe, lịch sử chat, báo cáo và file PDF được xóa ngay; bản sao lưu cơ sở dữ liệu tự động hết hạn theo chu kỳ của nhà cung cấp hạ tầng.",
    ],
  },
  {
    title: "Quyền của bạn",
    items: [
      "Xem và chỉnh sửa hồ sơ sức khỏe bất cứ lúc nào trong mục Hồ sơ.",
      "Rút lại sự đồng ý và xóa toàn bộ dữ liệu bằng chức năng Xóa tài khoản trong mục Tài khoản & mật khẩu.",
      "Yêu cầu cung cấp bản sao dữ liệu hoặc khiếu nại về việc xử lý dữ liệu" + (contact ? ` qua ${contact}.` : " qua kênh liên hệ của nhóm phát triển."),
    ],
  },
  {
    title: "Giới hạn của trợ lý AI",
    items: [
      MEDICAL_DISCLAIMER,
      "Dữ liệu dinh dưỡng được tổng hợp từ nguồn công khai và đang trong quá trình được chuyên gia dinh dưỡng rà soát; một số giá trị có thể thiếu hoặc chưa được xác minh.",
      "Nếu bạn đang mang thai, có bệnh lý mạn tính hoặc đang dùng thuốc, hãy hỏi ý kiến bác sĩ trước khi thay đổi chế độ ăn.",
    ],
  },
];

/** The policy body. `headingLevel` lets the page use h2 while the consent dialog nests it under its own title. */
export function PrivacyPolicy({ headingLevel = 2 }: { headingLevel?: 2 | 3 }) {
  const Heading = headingLevel === 2 ? "h2" : "h3";
  return (
    <div className="space-y-5">
      <p className="text-sm text-muted">Phiên bản {PRIVACY_POLICY_VERSION}</p>
      {SECTIONS.map((section) => (
        <section key={section.title} className="space-y-2">
          <Heading className="text-base font-semibold text-strong">{section.title}</Heading>
          <ul className="list-disc space-y-1.5 pl-5 text-sm leading-6 text-ink">
            {section.items.map((item) => <li key={item}>{item}</li>)}
          </ul>
        </section>
      ))}
    </div>
  );
}
