// Generates the Eden Nutrition logo system (Citrus Grove palette) from hand-built vector glyphs.
// Run: npm run brand  → writes SVG/PNG into public/brand, app icons into src/app + public, and docs/brand/brand-sheet.html.
import { mkdirSync, writeFileSync } from "node:fs";
import { dirname, resolve } from "node:path";
import { fileURLToPath } from "node:url";
import sharp from "sharp";

const ROOT = resolve(dirname(fileURLToPath(import.meta.url)), "..");
const OUT = resolve(ROOT, "public/brand");
const DOCS = resolve(ROOT, "../docs/brand");

export const PALETTE = {
  grove: { name: "Deep Grove", hex: "#16332B", use: "Chữ logo, nền tối, chữ chính" },
  citrus: { name: "Citrus", hex: "#FF8A3D", use: "Lát cam, điểm nhấn, CTA trên nền tối" },
  lime: { name: "Lime Zest", hex: "#C9E86A", use: "Lá, sparkle AI trên nền tối" },
  cream: { name: "Cream", hex: "#FFF7EA", use: "Nền sáng, cùi trắng của lát cam" },
};
const { grove, citrus, lime, cream } = Object.fromEntries(Object.entries(PALETTE).map(([k, v]) => [k, v.hex]));

// ---------- Glyphs: cap height 44, stem 8, drawn as filled paths (evenodd) ----------
const GLYPHS = {
  E: { w: 28, d: "M0 0H28V8H8V18H24V26H8V36H28V44H0Z" },
  D: { w: 38, d: "M0 0H16A22 22 0 0 1 16 44H0ZM8 8V36H16A14 14 0 0 0 16 8Z" },
  N: { w: 34, d: "M0 44V0H8.5L26 29V0H34V44H25.5L8 15V44Z" },
  U: { w: 32, d: "M0 0H8V28A8 8 0 0 0 24 28V0H32V28A16 16 0 0 1 0 28Z" },
  T: { w: 30, d: "M0 0H30V8H19V44H11V8H0Z" },
  R: { w: 31, d: "M0 0H17A13 13 0 0 1 22.5 24.8L31 44H22L14.5 26H8V44H0ZM8 8V18H17A5 5 0 0 0 17 8Z" },
  I: { w: 8, d: "M0 0H8V44H0Z" },
  O: { w: 44, d: "M0 22A22 22 0 1 0 44 22A22 22 0 1 0 0 22ZM8 22A14 14 0 1 1 36 22A14 14 0 1 1 8 22Z" },
};

function word(text, gap) {
  let x = 0;
  const parts = [];
  for (const ch of text) {
    const g = GLYPHS[ch];
    parts.push(`<path transform="translate(${x} 0)" d="${g.d}"/>`);
    x += g.w + gap;
  }
  return { svg: parts.join(""), width: x - gap };
}
const EDEN = word("EDEN", 8);
const NUTRITION = word("NUTRITION", 10);

// ---------- Mark: citrus slice + two-tone garden leaf + AI sparkle, in a 64×64 box ----------
const r2 = (n) => Math.round(n * 100) / 100;
const pt = (cx, cy, r, deg) => [r2(cx + r * Math.cos((deg * Math.PI) / 180)), r2(cy + r * Math.sin((deg * Math.PI) / 180))];

function wedges(cx, cy, r, count = 8, shift = 2.4, gapDeg = 4.5) {
  const step = 360 / count;
  let d = "";
  for (let i = 0; i < count; i++) {
    const a0 = i * step - 90 + step / 2;
    const mid = a0 + step / 2;
    const [ox, oy] = pt(cx, cy, shift, mid);
    const [x0, y0] = pt(cx, cy, r, a0 + gapDeg);
    const [x1, y1] = pt(cx, cy, r, a0 + step - gapDeg);
    d += `M${ox} ${oy}L${x0} ${y0}A${r} ${r} 0 0 1 ${x1} ${y1}Z`;
  }
  return d;
}

const CX = 30, CY = 36;
const RING = `M${CX - 24} ${CY}A24 24 0 1 0 ${CX + 24} ${CY}A24 24 0 1 0 ${CX - 24} ${CY}ZM${CX - 20.5} ${CY}A20.5 20.5 0 1 1 ${CX + 20.5} ${CY}A20.5 20.5 0 1 1 ${CX - 20.5} ${CY}Z`;
const SEGMENTS = wedges(CX, CY, 17.5);
// Leaf split along its midrib; halves nudged apart so the gap reads as the vein.
const LEAF_TOP = "M35.4 11.6C37.5 3.6 46 -0.4 57.4 1.2Z";
const LEAF_BOTTOM = "M36.8 14.4L58.8 4C57.6 13.6 48.8 18.8 36.8 14.4Z";
const SPARKLE = "M11 3.5Q12.1 9.9 18.5 11Q12.1 12.1 11 18.5Q9.9 12.1 3.5 11Q9.9 9.9 11 3.5Z";

const MARK_THEMES = {
  light: { flesh: citrus, pith: cream, leafTop: lime, leafBottom: grove, spark: citrus },
  dark: { flesh: citrus, pith: cream, leafTop: lime, leafBottom: cream, spark: lime },
  monoGrove: { flesh: grove, pith: null, leafTop: grove, leafBottom: grove, spark: grove },
  monoCream: { flesh: cream, pith: null, leafTop: cream, leafBottom: cream, spark: cream },
};

function markInner(theme, { sparkle = true } = {}) {
  const t = MARK_THEMES[theme];
  return [
    `<path fill="${t.flesh}" fill-rule="evenodd" d="${RING}"/>`,
    t.pith ? `<circle cx="${CX}" cy="${CY}" r="20.5" fill="${t.pith}"/>` : "",
    `<path fill="${t.flesh}" d="${SEGMENTS}"/>`,
    `<path fill="${t.leafTop}" d="${LEAF_TOP}"/>`,
    `<path fill="${t.leafBottom}" d="${LEAF_BOTTOM}"/>`,
    sparkle ? `<path fill="${t.spark}" d="${SPARKLE}"/>` : "",
  ].join("");
}

const svgDoc = (viewBox, body, title, bg) =>
  `<svg xmlns="http://www.w3.org/2000/svg" viewBox="${viewBox}" role="img" aria-label="${title}"><title>${title}</title>${bg ? `<rect x="${viewBox.split(" ")[0]}" y="${viewBox.split(" ")[1]}" width="${viewBox.split(" ")[2]}" height="${viewBox.split(" ")[3]}" fill="${bg}"/>` : ""}${body}</svg>\n`;

// ---------- Lockups ----------
const TEXT = { light: { eden: grove, nutrition: grove }, dark: { eden: cream, nutrition: citrus }, monoGrove: { eden: grove, nutrition: grove }, monoCream: { eden: cream, nutrition: cream } };

function primary(theme) {
  // Line 1: EDEN + mark (slice sits on the baseline). Line 2: NUTRITION stretched to the same width.
  const s = 0.9, tx = EDEN.width + 6 - 6 * s, ty = 44 - 60 * s;
  const lineW = r2(tx + 59 * s);
  const k = r2(lineW / NUTRITION.width);
  const body = `<g fill="${TEXT[theme].eden}" fill-rule="evenodd">${EDEN.svg}</g>`
    + `<g transform="translate(${r2(tx)} ${r2(ty)}) scale(${s})">${markInner(theme)}</g>`
    + `<g transform="translate(0 56) scale(${k})" fill="${TEXT[theme].nutrition}" fill-rule="evenodd">${NUTRITION.svg}</g>`;
  const h = 56 + 44 * k;
  return { body, viewBox: `-16 -24 ${r2(lineW + 32)} ${r2(h + 40)}` };
}

function horizontal(theme) {
  const ke = 0.7, eW = EDEN.width * ke, kn = r2(eW / NUTRITION.width);
  const top = 10, x = 74;
  const body = `${markInner(theme)}`
    + `<g transform="translate(${x} ${top}) scale(${ke})" fill="${TEXT[theme].eden}" fill-rule="evenodd">${EDEN.svg}</g>`
    + `<g transform="translate(${x} ${r2(top + 44 * ke + 7)}) scale(${kn})" fill="${TEXT[theme].nutrition}" fill-rule="evenodd">${NUTRITION.svg}</g>`;
  return { body, viewBox: `-4 -6 ${r2(x + eW + 12)} 76` };
}

function appIcon({ size = 512, radius = 112, scale = 6, sparkle = true } = {}) {
  // Mark's visual centre ≈ (32, 31) in its 64 box.
  const tx = r2(size / 2 - 32 * scale), ty = r2(size / 2 - 31 * scale);
  return `<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 ${size} ${size}"><rect width="${size}" height="${size}" rx="${radius}" fill="${grove}"/><g transform="translate(${tx} ${ty}) scale(${scale})">${markInner("dark", { sparkle })}</g></svg>\n`;
}

function ogImage() {
  const h = horizontal("light");
  return `<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1200 630"><rect width="1200" height="630" fill="${cream}"/>`
    + `<circle cx="1120" cy="560" r="260" fill="${citrus}" opacity=".12"/><circle cx="90" cy="60" r="150" fill="${lime}" opacity=".35"/>`
    + `<g transform="translate(210 170) scale(4.3)">${h.body}</g>`
    + `<text x="600" y="500" text-anchor="middle" font-family="Segoe UI, Arial, sans-serif" font-size="40" fill="${grove}">Vườn trái cây Việt, trong một ly hợp với bạn</text></svg>\n`;
}

// ---------- Write ----------
mkdirSync(OUT, { recursive: true });
mkdirSync(DOCS, { recursive: true });
const files = {};
const put = (name, svg) => { files[name] = svg; writeFileSync(resolve(OUT, name), svg); };

for (const [suffix, theme] of [["", "light"], ["-dark", "dark"], ["-mono", "monoGrove"], ["-mono-white", "monoCream"]]) {
  const p = primary(theme), h = horizontal(theme);
  put(`eden-logo-primary${suffix}.svg`, svgDoc(p.viewBox, p.body, "Eden Nutrition"));
  put(`eden-logo-horizontal${suffix}.svg`, svgDoc(h.viewBox, h.body, "Eden Nutrition"));
  put(`eden-mark${suffix}.svg`, svgDoc("0 0 64 64", markInner(theme), "Eden Nutrition"));
}
put("eden-app-icon.svg", appIcon());
put("eden-og-image.svg", ogImage());

const favicon = appIcon({ size: 64, radius: 14, scale: 0.86, sparkle: false });
writeFileSync(resolve(ROOT, "src/app/icon.svg"), favicon);

const png = (svg, size, file) => sharp(Buffer.from(svg), { density: 384 }).resize(size, size).png().toFile(file);
const pngW = (svg, w, file) => sharp(Buffer.from(svg), { density: 384 }).resize({ width: w }).png().toFile(file);
await Promise.all([
  png(appIcon(), 512, resolve(ROOT, "public/icon-512.png")),
  png(appIcon({ size: 192, radius: 42, scale: 2.25 }), 192, resolve(ROOT, "public/icon-192.png")),
  png(appIcon({ radius: 0, scale: 4.6 }), 512, resolve(ROOT, "public/icon-maskable-512.png")),
  png(appIcon({ size: 180, radius: 0, scale: 2 }), 180, resolve(ROOT, "src/app/apple-icon.png")),
  sharp(Buffer.from(ogImage()), { density: 144 }).resize(1200, 630).png().toFile(resolve(ROOT, "src/app/opengraph-image.png")),
  pngW(files["eden-logo-primary.svg"], 1200, resolve(OUT, "eden-logo-primary.png")),
  pngW(files["eden-logo-primary-dark.svg"], 1200, resolve(OUT, "eden-logo-primary-dark.png")),
  pngW(files["eden-logo-horizontal.svg"], 1200, resolve(OUT, "eden-logo-horizontal.png")),
]);
// The PDF report (backend/app/services/pdf_report_service.py) draws this in its page header.
const BACKEND_BRAND = resolve(ROOT, "../backend/app/assets/brand");
mkdirSync(BACKEND_BRAND, { recursive: true });
await pngW(files["eden-logo-horizontal.svg"], 900, resolve(BACKEND_BRAND, "eden-logo-horizontal.png"));

// ---------- Brand sheet ----------
const tile = (bg, svg, label, dark = false) =>
  `<figure class="tile" style="background:${bg}"><div class="art">${svg}</div><figcaption class="${dark ? "on-dark" : ""}">${label}</figcaption></figure>`;
const strip = (s) => s.replace(/<title>.*?<\/title>/, "");
const sheet = `<!DOCTYPE html>
<html lang="vi"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>Eden Nutrition – Bộ nhận diện logo</title>
<style>
:root{--grove:${grove};--citrus:${citrus};--lime:${lime};--cream:${cream};--line:#E8E1D3;--muted:#5B6B64}
*{box-sizing:border-box}body{margin:0;font-family:Poppins,"Segoe UI",Arial,sans-serif;background:#FBFAF6;color:var(--grove);line-height:1.6}
main{max-width:1080px;margin:0 auto;padding:48px 24px 80px}
header{display:flex;align-items:center;justify-content:space-between;gap:24px;border-bottom:1px solid var(--line);padding-bottom:24px;margin-bottom:40px}
header .logo{width:220px}h1{font-size:28px;margin:0}h2{font-size:20px;margin:48px 0 6px}p.lead{color:var(--muted);margin:0 0 20px;max-width:680px}
.grid{display:grid;gap:16px;grid-template-columns:repeat(auto-fit,minmax(240px,1fr))}
.tile{margin:0;border-radius:16px;border:1px solid var(--line);overflow:hidden;display:flex;flex-direction:column}
.tile .art{flex:1;display:flex;align-items:center;justify-content:center;padding:36px 28px;min-height:200px}
.tile .art svg{width:100%;max-height:150px}.tile.sm .art svg{max-width:96px}
figcaption{font-size:13px;padding:10px 16px;border-top:1px solid rgba(0,0,0,.06);background:rgba(255,255,255,.7)}
figcaption.on-dark{background:rgba(0,0,0,.18);color:var(--cream);border-top-color:rgba(255,255,255,.08)}
.sw{border-radius:16px;overflow:hidden;border:1px solid var(--line);background:#fff}.sw .chip{height:120px}.sw div.meta{padding:12px 16px;font-size:13px}
.sw b{display:block;font-size:15px}.sw code{font-family:Consolas,monospace;color:var(--muted)}
.icons{display:flex;gap:28px;align-items:flex-end;flex-wrap:wrap}.icons figure{margin:0;text-align:center;font-size:12px;color:var(--muted)}
.icons img{display:block;margin:0 auto 8px}
.rules{display:grid;gap:16px;grid-template-columns:repeat(auto-fit,minmax(300px,1fr))}
.rule{border:1px solid var(--line);border-radius:16px;padding:20px;background:#fff}.rule h3{margin:0 0 8px;font-size:16px}.rule ul{margin:0;padding-left:18px;color:var(--muted);font-size:14px}
.space{position:relative;padding:28px;border:1px dashed var(--citrus);border-radius:12px;background:var(--cream);display:inline-block}
.space svg{width:220px;display:block}
.dont .art svg{max-height:110px}
</style></head><body><main>
<header><div><h1>Eden Nutrition</h1><p class="lead" style="margin:0">Bộ nhận diện logo · bảng màu Citrus Grove</p></div><div class="logo">${strip(files["eden-logo-horizontal.svg"])}</div></header>

<h2>1. Logo chính</h2>
<p class="lead">Chữ EDEN dựng hình học, lát cam là "vườn trái cây", chiếc lá hai màu là dinh dưỡng xanh, ngôi sao nhỏ là AI. NUTRITION kéo bằng chiều rộng dòng trên.</p>
<div class="grid">
${tile(cream, strip(files["eden-logo-primary.svg"]), "Trên nền sáng (Cream)")}
${tile(grove, strip(files["eden-logo-primary-dark.svg"]), "Trên nền tối (Deep Grove)", true)}
${tile("#FFFFFF", strip(files["eden-logo-primary-mono.svg"]), "Một màu – in ấn, khắc, đóng dấu")}
${tile(citrus, strip(files["eden-logo-primary-mono-white.svg"]), "Đảo màu trên nền Citrus / ảnh", true)}
</div>

<h2>2. Logo ngang</h2>
<p class="lead">Dùng cho thanh điều hướng, header website, chữ ký email, nơi chiều cao bị giới hạn.</p>
<div class="grid">
${tile(cream, strip(files["eden-logo-horizontal.svg"]), "Ngang – nền sáng")}
${tile(grove, strip(files["eden-logo-horizontal-dark.svg"]), "Ngang – nền tối", true)}
</div>

<h2>3. Biểu tượng (mark)</h2>
<p class="lead">Dùng riêng khi không đủ chỗ cho chữ: avatar mạng xã hội, watermark, icon trong app.</p>
<div class="grid">
${tile(cream, strip(files["eden-mark.svg"]), "Màu – nền sáng").replace('class="tile"', 'class="tile sm"')}
${tile(grove, strip(files["eden-mark-dark.svg"]), "Màu – nền tối", true).replace('class="tile"', 'class="tile sm"')}
${tile("#FFFFFF", strip(files["eden-mark-mono.svg"]), "Một màu").replace('class="tile"', 'class="tile sm"')}
${tile(grove, strip(files["eden-mark-mono-white.svg"]), "Một màu trắng", true).replace('class="tile"', 'class="tile sm"')}
</div>

<h2>4. App icon và favicon</h2>
<p class="lead">Nền Deep Grove bo góc. Favicon bỏ ngôi sao để vẫn rõ ở 16 px.</p>
<div class="icons">
<figure><img src="../../frontend/public/icon-512.png" width="160" height="160" alt="App icon 512">512 · PWA</figure>
<figure><img src="../../frontend/public/icon-192.png" width="96" height="96" alt="App icon 192">192 · PWA</figure>
<figure><img src="../../frontend/src/app/apple-icon.png" width="72" height="72" alt="Apple touch icon" style="border-radius:16px">180 · Apple</figure>
<figure><img src="../../frontend/src/app/icon.svg" width="32" height="32" alt="Favicon 32">32</figure>
<figure><img src="../../frontend/src/app/icon.svg" width="16" height="16" alt="Favicon 16">16</figure>
</div>

<h2>5. Bảng màu Citrus Grove</h2>
<p class="lead">Logo chỉ dùng 4 màu này. Chữ nhỏ trên nền sáng luôn dùng Deep Grove; Citrus và Lime là màu nhấn, không dùng làm chữ trên nền Cream.</p>
<div class="grid">
${Object.values(PALETTE).map((c) => `<div class="sw"><div class="chip" style="background:${c.hex}"></div><div class="meta"><b>${c.name}</b><code>${c.hex}</code><br>${c.use}</div></div>`).join("\n")}
</div>

<h2>6. Quy tắc sử dụng</h2>
<div class="rules">
<div class="rule"><h3>Khoảng an toàn</h3><div class="space">${strip(files["eden-logo-horizontal.svg"])}</div><ul style="margin-top:12px"><li>Chừa trống tối thiểu bằng chiều cao chữ "E" quanh logo.</li></ul></div>
<div class="rule"><h3>Kích thước tối thiểu</h3><ul><li>Logo chính: rộng ≥ 120 px (màn hình), ≥ 30 mm (in).</li><li>Logo ngang: cao ≥ 28 px.</li><li>Biểu tượng: ≥ 16 px (dùng bản favicon không sparkle).</li></ul>
<h3 style="margin-top:16px">Font đi kèm</h3><ul><li>Tiêu đề và UI: Poppins 600/700 (đang dùng trong app).</li><li>Nội dung: Poppins 400, hoặc Be Vietnam Pro cho văn bản dài.</li></ul></div>
<div class="rule"><h3>Không nên</h3><ul><li>Kéo giãn, xoay, đổi tỉ lệ chữ và biểu tượng.</li><li>Đổi màu ngoài bảng Citrus Grove, thêm đổ bóng, gradient.</li><li>Đặt bản nền sáng lên ảnh rối hoặc nền tối (dùng bản -dark / -mono-white).</li><li>Dùng chữ Citrus hoặc Lime trên nền Cream (thiếu tương phản).</li></ul></div>
</div>

<h2>7. File</h2>
<p class="lead">Tất cả nằm trong <code>frontend/public/brand/</code>. Chạy lại <code>npm run brand</code> trong <code>frontend/</code> để sinh lại sau khi chỉnh <code>scripts/generate-brand.mjs</code>.</p>
</main></body></html>
`;
writeFileSync(resolve(DOCS, "brand-sheet.html"), sheet);
console.log("Brand assets written:", Object.keys(files).length, "SVG +", 8, "PNG + brand sheet");
