// Deck builder for result-report: outline.json (from slides_outline.py) -> .pptx with pptxgenjs.
//   set NODE_PATH to the folder that contains node_modules/pptxgenjs (Windows-style path, e.g. C:/Users/.../node), then pii-allow
//   node slides_build.js outline.json out.pptx
// One slide per outline entry: title, the unit's image as the main element (fitted, aspect kept), a short caption,
// status/real tags, speaker notes = the outline notes. No text is typed here: everything comes from the outline.
// Fails (non-zero exit) on a missing image or an empty field. Nothing is rendered or opened.
const fs = require("fs");
const pptxgen = require("pptxgenjs");

function pngSize(file) {
  const b = fs.readFileSync(file);
  if (b.readUInt32BE(0) !== 0x89504e47) throw new Error("not a PNG: " + file);
  return [b.readUInt32BE(16), b.readUInt32BE(20)];
}

const [, , outlinePath, outPath] = process.argv;
if (!outlinePath || !outPath) throw new Error("usage: node slides_build.js outline.json out.pptx");
const slides = JSON.parse(fs.readFileSync(outlinePath, "utf8"));
const pres = new pptxgen();
pres.layout = "LAYOUT_WIDE"; // 13.33 x 7.5 in
const INK = "1F1F1F", ACCENT = "0072B2", GREY = "5B5B5B", BG = "FFFFFF", DARK = "16324F";
pres.defineSlideMaster({ title: "RR_TITLE", background: { color: DARK },
  objects: [] });
pres.defineSlideMaster({ title: "RR_CONTENT", background: { color: BG },
  objects: [{ placeholder: { options: { name: "title", type: "title", x: 0.5, y: 0.25, w: 10.2, h: 0.8, fontFace: "Calibri", fontSize: 30, bold: true, color: INK, margin: 0, valign: "middle" }, text: "" } }] });

let section = null;
for (const s of slides) {
  if (!s.title || !s.id) throw new Error("slide without id/title");
  if (s.section !== section) { pres.addSection({ title: s.section }); section = s.section; }
  if (s.id === "title") {
    const sl = pres.addSlide({ masterName: "RR_TITLE", sectionTitle: s.section });
    sl.addText(s.title, { x: 0.8, y: 2.2, w: 11.7, h: 1.8, fontFace: "Calibri", fontSize: 44, bold: true, color: "FFFFFF", isTextBox: true, margin: 0, valign: "middle" });
    sl.addText(s.bullets.join(" "), { x: 0.8, y: 4.2, w: 11.7, h: 0.6, fontFace: "Calibri", fontSize: 22, color: "CADCFC", isTextBox: true, margin: 0 });
    sl.addNotes(s.notes);
    continue;
  }
  if (!s.image || !fs.existsSync(s.image)) throw new Error(`slide ${s.id}: image missing: ${s.image}`);
  if (!s.bullets.length) throw new Error(`slide ${s.id}: no caption`);
  const sl = pres.addSlide({ masterName: "RR_CONTENT", sectionTitle: s.section });
  sl.addText(s.title, { placeholder: "title" });
  if (s.tags.length) sl.addText(s.tags.join("  |  "), { x: 10.8, y: 0.3, w: 2.1, h: 0.7, fontFace: "Calibri", fontSize: 14, bold: true, color: ACCENT, align: "right", valign: "middle", isTextBox: true, margin: 0 });
  const [iw, ih] = pngSize(s.image);
  const tall = iw / ih < 1.2;
  const reg = tall ? { x: 0.5, y: 1.2, w: 6.4, h: 5.8 } : { x: 0.5, y: 1.15, w: 12.33, h: 4.85 };
  const k = Math.min(reg.w / iw, reg.h / ih);
  const w = iw * k, h = ih * k;
  sl.addImage({ path: s.image, x: reg.x + (reg.w - w) / 2, y: reg.y + (reg.h - h) / 2, w, h, altText: s.image_alt || s.title });
  const capBox = tall ? { x: 7.3, y: 1.4, w: 5.5, h: 4.5 } : { x: 0.5, y: 6.1, w: 12.33, h: 1.0 };
  sl.addText(s.bullets.map((t, i) => ({ text: t, options: { breakLine: i < s.bullets.length - 1 } })),
    { ...capBox, fontFace: "Calibri", fontSize: 20, color: INK, valign: tall ? "top" : "middle", isTextBox: true, margin: 0 });
  sl.addNotes(s.notes);
}
pres.writeFile({ fileName: outPath }).then(f => console.log("wrote " + f + ", " + slides.length + " slides"));
