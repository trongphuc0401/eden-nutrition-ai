// One place for every content image. To swap an image, drop a file in public/images/
// (e.g. report-cover.webp), then update `src` here. Keep the same aspect ratio.
export const images = {
  reportCover: { src: "/images/report-cover.webp", alt: "Ly sinh tố cam bên lát cam và ổi", width: 1200, height: 500 },
  emptyHistory: { src: "/images/empty-history.webp", alt: "", width: 960, height: 640 },
  emptySaved: { src: "/images/empty-saved.webp", alt: "", width: 960, height: 640 },
  processing: { src: "/images/processing.webp", alt: "", width: 960, height: 640 },
  signInHero: { src: "/images/signin-hero.webp", alt: "Hai ly sinh tố cam và bơ xanh tươi cùng trái cây nhiệt đới", width: 880, height: 880 },
} as const;

export type ImageKey = keyof typeof images;
