import type { Profile } from "./types";

// Overweight starts at BMI 23 for Vietnamese adults (QĐ 2892/BYT), matching the backend classification rules.
export const BMI_SCOPE_MIN = 23;

export const ALLERGY_GROUPS = [
  "Sữa",
  "Đậu phộng / Lạc",
  "Hạt cây / Hạt vỏ cứng",
  "Đậu nành",
  "Trái cây / Rau củ",
] as const;

export const TASTE_PREFERENCES = [
  "Ngọt dịu",
  "Ít ngọt",
  "Chua nhẹ",
  "Thanh mát",
  "Béo nhẹ",
  "Ít béo",
] as const;

export function isTastePreference(value: string): boolean {
  return (TASTE_PREFERENCES as readonly string[]).includes(value);
}

export const VIETNAM_PROVINCES: { value: string; label: string; group: string }[] = [
  // Miền Bắc (25)
  ...[
    "Hà Nội", "Hải Phòng", "Quảng Ninh", "Bắc Ninh", "Bắc Giang", "Hải Dương", "Hưng Yên", "Thái Bình",
    "Nam Định", "Ninh Bình", "Hà Nam", "Vĩnh Phúc", "Phú Thọ", "Thái Nguyên", "Tuyên Quang", "Hà Giang",
    "Cao Bằng", "Bắc Kạn", "Lạng Sơn", "Lào Cai", "Yên Bái", "Sơn La", "Điện Biên", "Lai Châu", "Hòa Bình",
  ].map((name) => ({ value: name, label: name, group: "Miền Bắc" })),
  // Miền Trung & Tây Nguyên (19)
  ...[
    "Đà Nẵng", "Thanh Hóa", "Nghệ An", "Hà Tĩnh", "Quảng Bình", "Quảng Trị", "Thừa Thiên Huế",
    "Quảng Nam", "Quảng Ngãi", "Bình Định", "Phú Yên", "Khánh Hòa", "Ninh Thuận", "Bình Thuận",
    "Kon Tum", "Gia Lai", "Đắk Lắk", "Đắk Nông", "Lâm Đồng",
  ].map((name) => ({ value: name, label: name, group: "Miền Trung & Tây Nguyên" })),
  // Miền Nam (19)
  ...[
    "TP. Hồ Chí Minh", "Cần Thơ", "Bình Dương", "Đồng Nai", "Bà Rịa - Vũng Tàu", "Tây Ninh", "Bình Phước",
    "Long An", "Tiền Giang", "Bến Tre", "Trà Vinh", "Vĩnh Long", "Đồng Tháp", "An Giang", "Kiên Giang",
    "Hậu Giang", "Sóc Trăng", "Bạc Liêu", "Cà Mau",
  ].map((name) => ({ value: name, label: name, group: "Miền Nam" })),
];

/** Nothing pre-filled: every value comes from the user during onboarding. */
export const emptyProfile: Profile = {
  age: 0, gender: "", heightCm: 0, weightKg: 0, hometown: "", activityLevel: "light",
  allergies: [], dislikes: [], preferences: [], notes: "", healthRestrictionStatus: "unknown",
};

export function bmi(profile: Pick<Profile, "heightCm" | "weightKg">) {
  return profile.heightCm > 0 && profile.weightKg > 0 ? profile.weightKg / ((profile.heightCm / 100) ** 2) : 0;
}

export function isProfileFilled(profile: Profile) { return profile.age >= 18 && profile.heightCm >= 100 && profile.weightKg > 25 && Boolean(profile.gender) && Boolean(profile.hometown); }

export function inScope(profile: Profile) { return bmi(profile) >= BMI_SCOPE_MIN; }

export function profileSummary(profile: Profile) {
  if (!isProfileFilled(profile)) return "Chưa hoàn tất hồ sơ.";
  return `${profile.gender}, ${profile.age} tuổi · ${profile.heightCm} cm · ${profile.weightKg} kg · BMI ${bmi(profile).toFixed(1)}`;
}
