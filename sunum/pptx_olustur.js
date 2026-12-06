// Sunumun (sunum/project/slides/*.html) düzenlenebilir PowerPoint kopyasını üretir.
// İçerik HTML slaytlarıyla aynıdır; konuşmacı notları her slaydın <aside> metninden okunur.
//
// Çalıştırma (proje kökünden; pptxgenjs kurulu bir klasörün node_modules'u NODE_PATH'te olmalı):
//   node sunum/pptx_olustur.js            → sunum/BookCrossing_SVDpp_Sunum.pptx
//
// Ölçek: HTML slayt 1920×1080 px; PowerPoint geniş düzen 13,333×7,5 inç. 1 px = 1/144 inç, yazı 1 px = 0,5 pt.
const fs = require("fs");
const path = require("path");
const pptxgen = require("pptxgenjs");

const KOK = path.resolve(__dirname, "..");
const SEKIL = (ad) => path.join(KOK, "outputs", "figures", `${ad}.png`);
const CIKTI = path.join(__dirname, "BookCrossing_SVDpp_Sunum.pptx");

const THEME = {
  name: "Book-Crossing",
  headFontFace: "Arial",
  bodyFontFace: "Arial",
  colors: {
    dk1: "3B4657", lt1: "FFFFFF", dk2: "16233A", lt2: "F6F5F1",
    accent1: "B04E16", accent2: "2F6690", accent3: "F2A56E", accent4: "5D6878",
    accent5: "E9EDF0", accent6: "C9D3DE", hlink: "2F6690", folHlink: "5D6878",
  },
};
// Tema dışındaki ara tonlar (kart zemini, seçili satır vb.)
const KART = "FDFCF9", SECILI = "F6E2D3", KOYU_SECILI = "24365A", KOD_METIN = "E6EDF3", KOD_YORUM = "9FB0C4", CIZGI = "D3D9DF";

const pres = new pptxgen();
pres.layout = "LAYOUT_WIDE";
pres.title = "Book-Crossing + SVD++ — Veri Madenciliği Sunumu";
pres.theme = { headFontFace: THEME.headFontFace, bodyFontFace: THEME.bodyFontFace };
const C = pres.SchemeColor;
const R = {   // renk kısaltmaları
  metin: C.text1, koyu: C.text2, beyaz: C.background1, acik: C.background2,
  vurgu: C.accent1, mavi: C.accent2, koyuVurgu: C.accent3, soluk: C.accent4, acik2: C.accent5, koyuMetin: C.accent6,
};

// ---------------------------------------------------------------- birimler ve yardımcılar
const IN = (px) => px / 144;            // px → inç
const PT = (px) => px / 2;              // px → punto
const X0 = 128, GEN = 1664;             // sol kenar boşluğu ve içerik genişliği (px)
const Y0 = 282;                         // başlığın altında içeriğin başladığı yer (px)

// Bir metnin kaç px yükseklik tutacağını kabaca tahmin eder (Arial'de ortalama harf ≈ 0,5 × yazı boyu).
function yukseklik(metin, fpx, wpx, satirAraligi = 1.45) {
  const paragraflar = String(metin).replace(/\*\*/g, "").split("\n");
  const satir = paragraflar.reduce((t, p) => t + Math.max(1, Math.ceil((p.length * 0.5 * fpx) / wpx)), 0);
  return satir * fpx * satirAraligi;
}

// "**kalın**" ve "\n" içeren metni pptxgenjs parçalarına (run) çevirir.
function parcalar(metin, temel = {}) {
  const sonuc = [];
  const paragraflar = String(metin).split("\n");
  paragraflar.forEach((p, i) => {
    const bolumler = p.split(/(\*\*[^*]+\*\*)/).filter((b) => b !== "");
    bolumler.forEach((b, j) => {
      const kalin = b.startsWith("**");
      const o = { ...temel };
      if (kalin) o.bold = true;
      if (j === bolumler.length - 1 && i < paragraflar.length - 1) o.breakLine = true;
      sonuc.push({ text: kalin ? b.slice(2, -2) : b, options: o });
    });
  });
  return sonuc;
}

// Metin kutusu: konum px, yazı boyu px (HTML ile aynı sayılar).
function yaz(s, metin, { x, y, w, h, f = 28, renk = R.metin, kalin = false, hiza = "left", italik = false, ad, satirAraligi = 1.25, yaziTipi } = {}) {
  const o = {
    x: IN(x), y: IN(y), w: IN(w), h: IN(h ?? yukseklik(metin, f, w) + 8),
    fontSize: PT(f), color: renk, bold: kalin, italic: italik, align: hiza, valign: "top",
    margin: 0, isTextBox: true, lineSpacingMultiple: satirAraligi, fit: "none",
  };
  if (ad) o.objectName = ad;
  if (yaziTipi) o.fontFace = yaziTipi;
  s.addText(typeof metin === "string" ? parcalar(metin) : metin, o);
}

// Madde işaretli liste. ogeler: dizi (her biri "**kalın** metin" olabilir)
function liste(s, ogeler, { x, y, w, h, f = 28, renk = R.metin, aralik = 14, numarali = false, satirAraligi = 1.2 }) {
  const runs = [];
  ogeler.forEach((oge, i) => {
    const p = parcalar(oge);
    p[0].options.bullet = numarali ? { type: "number", indent: PT(f) * 1.4 } : { indent: PT(f) * 1.1 };
    p[0].options.paraSpaceAfter = i < ogeler.length - 1 ? PT(aralik) : 0;
    p[p.length - 1].options.breakLine = i < ogeler.length - 1;
    runs.push(...p);
  });
  s.addText(runs, {
    x: IN(x), y: IN(y), w: IN(w), h: IN(h), fontSize: PT(f), color: renk, valign: "top", margin: 0,
    isTextBox: true, lineSpacingMultiple: satirAraligi,
  });
}

// Kart: üstte ince renkli çizgi, içinde (büyük sayı) + başlık + metin
function kart(s, { x, y, w, h, renk = "vurgu", sayi, baslik, metin, h3 = 34, pf = 24, sayiRenk }) {
  s.addShape(pres.shapes.RECTANGLE, { x: IN(x), y: IN(y), w: IN(w), h: IN(h), fill: { color: KART }, line: { type: "none" }, objectName: "kart" });
  s.addShape(pres.shapes.RECTANGLE, { x: IN(x), y: IN(y), w: IN(w), h: IN(6), fill: { color: renk === "mavi" ? R.mavi : R.vurgu }, line: { type: "none" } });
  const ic = w - 64;
  let yy = y + 6 + 28;
  if (sayi) {
    yaz(s, sayi, { x: x + 32, y: yy, w: ic, h: 62, f: 56, kalin: true, renk: sayiRenk ?? (renk === "mavi" ? R.mavi : R.vurgu), satirAraligi: 1 });
    yy += 62 + 12;
  }
  if (baslik) {
    const bh = yukseklik(baslik, h3, ic, 1.2);
    yaz(s, baslik, { x: x + 32, y: yy, w: ic, h: bh, f: h3, kalin: true, renk: R.koyu, satirAraligi: 1 });
    yy += bh + 12;
  }
  if (metin) yaz(s, metin, { x: x + 32, y: yy, w: ic, h: y + h - yy - 20, f: pf });
}

// Yan yana kartlar
function kartlar(s, liste_, { y, h, x = X0, w = GEN, bosluk = 32, ...ortak }) {
  const kw = (w - bosluk * (liste_.length - 1)) / liste_.length;
  liste_.forEach((k, i) => kart(s, { x: x + i * (kw + bosluk), y, w: kw, h, ...ortak, ...k }));
}

// Tablo. satirlar: [[hücre, ...], ...]; ilk satır başlık. secili/ara: vurgulanacak satır indeksleri
function tablo(s, satirlar, { x = X0, y, w = GEN, colW, f = 26, satirH = 54, sag = [], secili = [], ara = [], koyuZemin = false }) {
  const kenar = { type: "solid", pt: 0.75, color: koyuZemin ? "33476B" : CIZGI };
  const rows = satirlar.map((satir, r) => satir.map((hucre, c) => {
    const o = { align: sag.includes(c) ? "right" : "left", valign: "middle", margin: [0.03, 0.09, 0.03, 0.09],
      border: [{ type: "none" }, { type: "none" }, kenar, { type: "none" }] };
    if (r === 0) { o.bold = true; o.color = koyuZemin ? R.acik : R.acik; o.fill = { color: koyuZemin ? R.vurgu : R.koyu }; }
    else {
      o.color = koyuZemin ? R.acik : R.metin;
      if (secili.includes(r)) o.fill = { color: koyuZemin ? KOYU_SECILI : SECILI };
      else if (ara.includes(r)) o.fill = { color: KART };
    }
    if (typeof hucre === "object") return { text: hucre.text, options: { ...o, ...hucre.options } };
    return { text: String(hucre), options: o };
  }));
  s.addTable(rows, { x: IN(x), y: IN(y), w: IN(w), colW: colW.map((p) => IN(w * p)), fontSize: PT(f), rowH: IN(satirH), objectName: "tablo" });
}

// Görsel (HTML'deki px boyutlarıyla); ortala=true ise yatayda ortalanır
function gorsel(s, ad, { x, y, w, h, ortala = false, alt }) {
  s.addImage({ path: SEKIL(ad), x: IN(ortala ? (1920 - w) / 2 : x), y: IN(y), w: IN(w), h: IN(h), altText: alt, objectName: ad });
}

// Koyu zeminli kod kutusu. satirlar: [[metin, yorum?], ...]
function kod(s, satirlar, { x = X0, y, w = GEN, f = 24 }) {
  const runs = [];
  satirlar.forEach(([m, yorum], i) => {
    runs.push({ text: m, options: { color: KOD_METIN, breakLine: !yorum && i < satirlar.length - 1 } });
    if (yorum) runs.push({ text: yorum, options: { color: KOD_YORUM, breakLine: i < satirlar.length - 1 } });
  });
  const h = satirlar.length * f * 1.5 + 56;
  s.addText(runs, {
    shape: pres.shapes.ROUNDED_RECTANGLE, rectRadius: IN(12), x: IN(x), y: IN(y), w: IN(w), h: IN(h),
    fill: { color: R.koyu }, line: { type: "none" }, fontFace: "Courier New", fontSize: PT(f), valign: "middle",
    margin: [PT(32), PT(28), PT(32), PT(28)], lineSpacingMultiple: 1.25, objectName: "kod",
  });
  return h;
}

// Konuşmacı notları: HTML slaydındaki <aside> metni
function not(s, ad) {
  const html = fs.readFileSync(path.join(__dirname, "project", "slides", `${ad}.html`), "utf8");
  const m = html.match(/<aside>([\s\S]*?)<\/aside>/);
  if (!m) return;
  const metin = m[1].replace(/<[^>]+>/g, "").replace(/&amp;/g, "&").replace(/&lt;/g, "<").replace(/&gt;/g, ">")
    .replace(/&#160;/g, " ").replace(/\s+/g, " ").trim();
  s.addNotes(metin);
}

// ---------------------------------------------------------------- düzenler (layout)
const numara = (renk) => ({ x: IN(1920 - 128 - 120), y: IN(1080 - 64 - 30), w: IN(120), h: IN(30), fontSize: 10, color: renk, align: "right" });
function duzen(ad, zemin, ustRenk, baslikRenk, numaraRenk) {
  pres.defineSlideMaster({
    title: ad,
    background: { color: zemin },
    objects: [
      { placeholder: { options: { name: "ust", type: "body", x: IN(X0), y: IN(128), w: IN(GEN), h: IN(36), fontSize: PT(24), bold: true, color: ustRenk, margin: 0, valign: "top", charSpacing: 1 }, text: "" } },
      { placeholder: { options: { name: "title", type: "title", x: IN(X0), y: IN(178), w: IN(GEN), h: IN(70), fontSize: PT(56), bold: true, color: baslikRenk, margin: 0, valign: "top", align: "left" }, text: "" } },
    ],
    slideNumber: numara(numaraRenk),
  });
}
duzen("ACIK", R.acik, R.vurgu, R.koyu, "5D6878");
duzen("ALT", R.acik2, R.vurgu, R.koyu, "5D6878");
duzen("KOYU", R.koyu, R.koyuVurgu, R.acik, "C9D3DE");
pres.defineSlideMaster({
  title: "KAPAK",
  background: { color: R.koyu },
  objects: [
    { placeholder: { options: { name: "ust", type: "body", x: IN(X0), y: IN(128), w: IN(GEN), h: IN(36), fontSize: PT(24), bold: true, color: R.koyuVurgu, margin: 0, valign: "top" }, text: "" } },
    { placeholder: { options: { name: "title", type: "title", x: IN(X0), y: IN(390), w: IN(GEN), h: IN(220), fontSize: PT(96), bold: true, color: R.acik, margin: 0, valign: "bottom", align: "left", lineSpacingMultiple: 0.95 }, text: "" } },
  ],
});

// Bölümler deck.json'daki sırayla
const BOLUM = { giris: "Giriş", veri: "Veri seti", benzerlik: "Benzerlik ve uzaklık", deney1: "Algoritma ve Deney I",
  onisleme: "Ön işleme", deney2: "Deney II ve karşılaştırma", ek: "Ek deneyler ve özet", son: "Kod, sonuç, kaynaklar" };
let aktifBolum = null;
function slayt(ad, bolum, duzenAdi, ust, baslik) {
  if (bolum !== aktifBolum) { pres.addSection({ title: BOLUM[bolum] }); aktifBolum = bolum; }
  const s = pres.addSlide({ masterName: duzenAdi, sectionTitle: BOLUM[bolum] });
  s.addText(ust, { placeholder: "ust" });
  s.addText(baslik, { placeholder: "title" });
  not(s, ad);
  return s;
}

// ================================================================ SLAYTLAR
// 1 · Kapak
{
  const s = slayt("kapak", "giris", "KAPAK", "Veri Madenciliği · 2026–2027 Güz · Proje Ödevi", "Ön işleme, SVD++ öneri modelini iyileştirir mi?");
  s.addShape(pres.shapes.RECTANGLE, { x: IN(X0), y: IN(180), w: IN(160), h: IN(8), fill: { color: R.koyuVurgu }, line: { type: "none" } });
  yaz(s, "Book-Crossing veri setinde ham veri ile ön işlenmiş verinin karşılaştırılması", { x: X0, y: 632, w: GEN, f: 28, renk: R.koyuMetin });
  yaz(s, "[Öğrenci 1 Ad Soyad — Numara] · [Öğrenci 2 Ad Soyad — Numara]", { x: X0, y: 870, w: GEN, f: 28, renk: R.acik });
  yaz(s, "BANÜ Bilgisayar Mühendisliği · Dr. Öğr. Üyesi Bahar Milani", { x: X0, y: 920, w: GEN, f: 24, renk: R.koyuMetin });
}

// 2 · Problem
{
  const s = slayt("problem", "giris", "ALT", "Problem ve amaç", "Bir kullanıcı, henüz okumadığı bir kitaba kaç puan verir?");
  const g = "Öneri sistemi problemi: Book-Crossing kullanıcılarının 1–10 arası puanlarından, görülmemiş (kullanıcı, kitap) çiftlerinin puanını tahmin etmek ve kullanıcıya en yüksek tahminli kitapları önermek.";
  yaz(s, g, { x: X0, y: Y0, w: GEN, f: 28 });
  kartlar(s, [
    { baslik: "Deney I — ham veri", metin: "Veri olduğu gibi kullanılır; sadece modelin çalışması için zorunlu minimum düzenleme yapılır. SVD++ ile eğitim ve test." },
    { baslik: "Deney II — ön işlenmiş veri", metin: "Temizleme, bütünleştirme, dönüştürme, indirgeme. Aynı model, aynı parametreler, aynı test seti, aynı metrikler.", renk: "mavi" },
    { baslik: "Araştırma sorusu", metin: "Ön işleme tahmin başarısını değiştiriyor mu? Artıyorsa, azalıyorsa ya da değişmiyorsa: neden?" },
  ], { y: 440, h: 300 });
}

// 3 · Veri
{
  const s = slayt("veri", "veri", "ACIK", "Veri setinin kaynağı ve özellikleri", "Book-Crossing: üç tablo, 1,15 milyon puan");
  kartlar(s, [
    { sayi: "278.858", baslik: "Users", metin: "Kullanıcı kimliği, konum (şehir, eyalet ve ülke tek metinde), yaş" },
    { sayi: "271.360", baslik: "Books", metin: "ISBN, başlık, yazar, yayın yılı, yayınevi, 3 kapak görseli bağlantısı" },
    { sayi: "1.149.780", baslik: "Ratings", metin: "Kullanıcı kimliği, ISBN, puan (0–10)" },
  ], { y: Y0, h: 290 });
  const sol = (GEN - 56) * 3 / 5, sagX = X0 + sol + 56, sagW = GEN - sol - 56;
  yaz(s, "Kaynak", { x: X0, y: 620, w: sol, h: 44, f: 34, kalin: true, renk: R.koyu });
  s.addText([
    { text: "Kaggle — Book Recommendation Dataset (arashnic)", options: { breakLine: true } },
    { text: "kaggle.com/datasets/arashnic/book-recommendation-dataset", options: { hyperlink: { url: "https://www.kaggle.com/datasets/arashnic/book-recommendation-dataset" }, color: R.mavi, breakLine: true } },
    { text: "Orijinal derleme: Ziegler vd. (2005), Book-Crossing topluluğundan, 2004" },
  ], { x: IN(X0), y: IN(676), w: IN(sol), h: IN(120), fontSize: PT(24), color: R.metin, margin: 0, valign: "top", isTextBox: true, lineSpacingMultiple: 1.2 });
  yaz(s, "Puanlar iki türlü", { x: sagX, y: 620, w: sagW, h: 44, f: 34, kalin: true, renk: R.koyu });
  yaz(s, "Açık puan (1–10): **433.671** (%37,7)\n0 = örtük etkileşim: **716.109** (%62,3)", { x: sagX, y: 676, w: sagW, f: 28 });
}

// 4 · Sorunlar
{
  const s = slayt("sorunlar", "veri", "ALT", "Veri problemleri", "Sorun envanteri: ne bulduk, nasıl çözdük?");
  tablo(s, [
    ["Tablo", "Problem", "Etkilenen", "Çözüm"],
    ["Ratings", "0 = puan değil, örtük etkileşim", "716.109", "Açık puanlardan ayrıldı"],
    ["Users", "Yaş eksik", "110.762 (%39,7)", "Ülke medyanıyla doldurma"],
    ["Users", "Aykırı yaş (5'ten küçük, 100'den büyük)", "1.248", "Alan kuralı → doldurma"],
    ["Users", "Konum tek metin, ülke yazımları farklı", "708 yazım", "Ayrıştırma + eşleme"],
    ["Books", "Hatalı yayın yılı (0, 2006 sonrası, kayık satır)", "4.644", "Düzeltme + doldurma"],
    ["Books", "HTML kodu (&amp; vb.)", "20.956", "html.unescape"],
    ["Books", "Bozuk karakter (mojibake)", "10.515", "ftfy + çift kat onarım"],
    ["Books", "Aynı eser, farklı ISBN (baskılar)", "25.403 ISBN", "Entity identification"],
    ["Ratings", "Geçersiz ISBN biçimi", "10.798", "Kanıta dayalı onarım"],
    ["Ratings", "Books'ta olmayan ISBN", "118.644", "Tutuldu (model ISBN kullanır)"],
    ["Tümü", "Aşırı seyreklik, uzun kuyruk", "Matris %99,997 boş", "Doğrulamada test edildi"],
  ], { y: Y0, colW: [0.11, 0.40, 0.18, 0.31], f: 24, satirH: 54 });
}

// 5 · İstatistik
{
  const s = slayt("istatistik", "veri", "ACIK", "İstatistiksel analiz", "Puanlar 7–9'a yığılmış, dağılım sola çarpık");
  const sol = (GEN - 56) * 3 / 5, sagX = X0 + sol + 56, sagW = GEN - sol - 56;
  gorsel(s, "01_puan_dagilimi", { x: X0, y: Y0, w: 940, h: 397, alt: "Puan dağılımı çubuk grafiği: 0 puanı yaklaşık 716 bin ile en yüksek çubuk; açık puanlarda en sık 8, sonra 10 ve 7." });
  yaz(s, "Kırmızı çubuk: 0 (örtük etkileşim). Açık puanlarda en sık değer 8.", { x: X0, y: Y0 + 397 + 12, w: 940, f: 24, renk: R.soluk });
  const kutu = [["7,60", "Ortalama", R.vurgu], ["8", "Medyan ve mod", R.vurgu], ["1,84", "Standart sapma", R.mavi],
    ["−0,66", "Çarpıklık", R.mavi], ["7–9", "Q1–Q3 (IQR = 2)", R.vurgu], ["~%4,5", "1–4 arası puanların payı", R.mavi]];
  const kw = (sagW - 28) / 2;
  kutu.forEach(([sayi, etiket, renk], i) => {
    const x = sagX + (i % 2) * (kw + 28), y = Y0 + Math.floor(i / 2) * 125;
    yaz(s, sayi, { x, y, w: kw, h: 62, f: 56, kalin: true, renk, satirAraligi: 1 });
    yaz(s, etiket, { x, y: y + 66, w: kw, h: 36, f: 24, renk: R.soluk });
  });
  yaz(s, "Kullanıcılar çoğunlukla beğendikleri kitaplara puan veriyor; düşük puan çok az. Bu, modelin düşük puanları tahmin etmesini zorlaştıracak.",
    { x: sagX, y: Y0 + 3 * 125 + 12, w: sagW, f: 24 });
}

// 6 · Görselleştirme
{
  const s = slayt("gorsel", "veri", "ALT", "Görselleştirme", "Uzun kuyruk: az sayıda kitap çok popüler");
  gorsel(s, "01_long_tail", { y: Y0, w: 1300, h: 400, ortala: true, alt: "Solda log-log ölçekte kitap popülerliği düz bir çizgi gibi azalıyor; sağda kümülatif eğri, kitapların yaklaşık yüzde 10'unun puanların yarısını aldığını gösteriyor." });
  kartlar(s, [
    { sayi: "%10", metin: "kitap, açık puanların yarısını alıyor" },
    { sayi: "%69,7", metin: "kitabın yalnızca tek açık puanı var (185.973 kitaptan 129.621)", renk: "mavi" },
    { sayi: "%58,3", metin: "kullanıcı yalnızca tek açık puan vermiş (77.805 kullanıcıdan)" },
  ], { y: Y0 + 400 + 32, h: 220, pf: 28 });
}

// 7 · Benzerlik
{
  const s = slayt("benzerlik", "benzerlik", "ACIK", "Benzerlik ve uzaklık ölçümleri", "Kullanıcılar birbirine çok az benziyor");
  gorsel(s, "03b_kullanici_benzerlik_matrisleri", { y: Y0, w: 1450, h: 343, ortala: true, alt: "En aktif 30 kullanıcı için dört benzerlik matrisi: kosinüs en fazla 0,12, merkezlenmiş kosinüs eksi 0,015 ile 0,028 arası, Jaccard en fazla 0,076, simple matching 0,948 ile 0,997 arası." });
  kartlar(s, [
    { baslik: "Benzerlikler çok düşük", metin: "En aktif 30 kullanıcıda bile kosinüs ≤ 0,12, Jaccard ≤ 0,076. Ortak kitap çok az; komşuluk tabanlı yöntemler zorlanır." },
    { baslik: "Kosinüs ≈ Jaccard", metin: "Sıra korelasyonu 0,83. Puanlar 7–10'a yığıldığı için puan benzerliği pratikte “ortak kitap var mı?” sorusuna dönüşüyor.", renk: "mavi" },
    { baslik: "Simple matching uymuyor", metin: "Herkes herkese %95'ten fazla benzer: iki kullanıcının da okumadığı kitaplar benzerlik sayılıyor. Seyrek ikili veride Jaccard kullanılmalı." },
  ], { y: Y0 + 343 + 32, h: 300 });
}

// 8 · Uzaklık
{
  const s = slayt("uzaklik", "benzerlik", "ALT", "Benzerlik ve uzaklık ölçümleri", "Uzaklık hesabında ölçekleme belirleyici");
  const sol = (GEN - 56) * 2 / 5, sagX = X0 + sol + 56, sagW = GEN - sol - 56;
  gorsel(s, "03b_komsu_uyusmasi", { x: X0, y: Y0, w: 600, h: 450, alt: "En yakın komşu uyuşma ısı haritası: ölçekli Minkowski ölçümleri birbiriyle yüzde 47 ile 87 arasında uyuşuyor, ölçeksiz Öklid ise hepsiyle yalnızca yüzde 9 ile 15 arasında." });
  yaz(s, "3.000 kullanıcıda en yakın komşu iki ölçümde aynı mı? (%)", { x: X0, y: Y0 + 450 + 12, w: sol, f: 24, renk: R.soluk });
  liste(s, [
    "**Minkowski ailesi** (Manhattan, Öklid, p = 3, Supremum): p büyüdükçe uzaklık tek bir özelliğe bağımlı hale geliyor.",
    "**Ölçeklemeden:** ham Öklid'in en yakın komşusu, ölçekli ölçümlerle sadece %9–15 uyuşuyor. Kitap sayısı gibi sayımlar diğer özellikleri eziyor → log + Z-Score şart.",
    "**Gower:** sayısal + nominal (ülke) + sıralı (yaş grubu) tek ölçüde; eksik ülke silinmeden hesaptan çıkarıldı.",
    "**Kitap–kitap:** Harry Potter 1'in en yakın komşuları serinin diğer kitapları; sadece okuma davranışından.",
    "**k-NN aykırılık:** 119 aykırı kullanıcı (süper okurlar, her kitaba 5 verenler, uç yaşlar); incelendi, silinmedi.",
  ], { x: sagX, y: Y0, w: sagW, h: 680, f: 28 });
}

// 9 · Yöntem
{
  const s = slayt("yontem", "deney1", "ACIK", "Problem ve algoritma", "SVD++: gizli faktörler + örtük geri bildirim");
  const kw = (GEN - 64) / 2, sagX = X0 + kw + 64;
  let h = kod(s, [["tahmin = μ + b_u + b_i"], ["      + q_i · (p_u + |N(u)|^(-1/2) · Σ y_j)"]], { x: X0, y: Y0, w: kw });
  liste(s, ["μ: genel puan ortalaması", "b_u, b_i: kullanıcının ve kitabın ortalamadan sapması",
    "p_u, q_i: kullanıcı ve kitabın 20 boyutlu gizli faktörleri", "y_j: kullanıcının puanladığı kitaplardan gelen örtük bilgi"],
  { x: X0, y: Y0 + h + 24, w: kw, h: 300, f: 28 });
  yaz(s, "Koren (2008); Surprise kütüphanesi (Hug, 2020). Model sadece (kullanıcı, kitap, puan) üçlüsünü kullanır.", { x: X0, y: Y0 + h + 24 + 310, w: kw, f: 24, renk: R.soluk });
  yaz(s, "Sabit parametreler (iki deneyde aynı)", { x: sagX, y: Y0, w: kw, h: 44, f: 34, kalin: true, renk: R.koyu });
  h = kod(s, [["n_factors = 20 · n_epochs = 20"], ["lr_all = 0,007 · reg_all = 0,02 · tohum = 42"]], { x: sagX, y: Y0 + 56, w: kw });
  yaz(s, "Deney düzeni", { x: sagX, y: Y0 + 56 + h + 24, w: kw, h: 44, f: 34, kalin: true, renk: R.koyu });
  liste(s, ["Açık puanlar %80 eğitim / %20 test (tohum 42)", "Test seti iki deneyde aynı: 86.735 puan, puan_id ile doğrulandı",
    "Metrikler: RMSE, MAE, Precision@K, Recall@K (K = 5, 10; puan ≥ 7 = ilgili)", "**Deney I'deki tek düzenleme:** 0 puanlar ayrıldı (zorunlu minimum)"],
  { x: sagX, y: Y0 + 56 + h + 24 + 56, w: kw, h: 330, f: 28 });
}

// 10 · Deney I
{
  const s = slayt("deney1", "deney1", "ALT", "Deney I sonuçları", "Ham veri ile SVD++: RMSE 1,657");
  const kw = (GEN - 64) / 2, sagX = X0 + kw + 64;
  tablo(s, [["Metrik", "Deney I"], ["RMSE", "1,657"], ["MAE", "1,275"], ["Precision@10", "0,691"], ["Recall@10", "0,705"], ["F1@10", "0,698"],
    ["Referans: herkese ortalama", "RMSE 1,850"]], { x: X0, y: Y0, w: kw, colW: [0.6, 0.4], sag: [1], ara: [6], satirH: 54 });
  yaz(s, "Model, en basit tahmin yönteminden ~%10 daha iyi. NDCG@10 (0,965) ve HitRate@10 (≈1) ayırt edici değil: test kullanıcılarının çoğunun yalnızca 1–5 test kitabı var.",
    { x: X0, y: Y0 + 7 * 54 + 24, w: kw, f: 24 });
  gorsel(s, "02_deney1_soguk_baslangic_rmse", { x: sagX, y: Y0, w: 800, h: 349, alt: "Soğuk başlangıç gruplarına göre RMSE: ikisi de biliniyor 1,64, sadece kullanıcı biliniyor 1,63, sadece kitap biliniyor 1,74, ikisi de yeni 1,98." });
  yaz(s, "Test kitaplarının **%32,7**'si eğitimde hiç yok (soğuk başlangıç). Kullanıcı da kitap da yeniyse RMSE 1,98'e çıkıyor.", { x: sagX, y: Y0 + 349 + 20, w: kw, f: 24 });
  yaz(s, "Eğitim: 346.936 açık puan · 68.312 kullanıcı · 158.852 kitap · Test: 86.735 puan", { x: X0, y: 1080 - 64 - 36, w: GEN - 160, h: 36, f: 24, renk: R.soluk });
}

// 11 · Ön işleme
{
  const s = slayt("onisleme", "onisleme", "ACIK", "Ön işleme yöntemleri", "Kural: önce düzelt, silmek son çare");
  const ust = [
    ["Eksik değer", "Yaş: 5 yöntem karşılaştırıldı, ülke medyanı seçildi. Yıl: yazar → yayınevi → genel medyan."],
    ["Aykırı değer", "Yaş için alan kuralı, IQR, Z-Score ve DBSCAN karşılaştırıldı; 5–100 alan kuralı seçildi."],
    ["Metin onarımı", "html.unescape, ftfy ve çift kat bozuk karakter onarımı. Ülke yazımları 708 → 204."],
    ["Ayrıklaştırma, PCA", "Yaş: eşit genişlik, eşit frekans, düzleştirme. PCA: 2 bileşen ≈ %65 varyans. Örnekleme: SRSWOR, SRSWR, tabakalı."],
  ];
  const alt = [
    ["Bütünleştirme", "Aynı başlık + yazar → tek kitap_id (entity identification). Kanıta dayalı ISBN onarımı."],
    ["Sızıntı kontrolü", "Test ile aynı (kullanıcı, eser) çifti olan 346 eğitim satırı çıkarıldı."],
    ["Normalizasyon", "Ortalama merkezleme, Z-Score, Min-Max ve ondalık ölçekleme karşılaştırıldı."],
    ["Seyrek filtre", "Az puanlı kullanıcı ve kitapları çıkarmanın 8 farklı eşiği karşılaştırıldı."],
  ];
  kartlar(s, ust.map(([b, m]) => ({ baslik: b, metin: m })), { y: Y0, h: 290, bosluk: 28, h3: 30 });
  kartlar(s, alt.map(([b, m]) => ({ baslik: b, metin: m, renk: "mavi" })), { y: Y0 + 290 + 28, h: 270, bosluk: 28, h3: 30 });
  yaz(s, "Üst sıra (turuncu çizgi): veri kalitesi ve analiz; modele girmez. Alt sıra (mavi çizgi): modelin gördüğü veriyi değiştirir; normalizasyon ve seyrek filtre doğrulama setinde test edildi.",
    { x: X0, y: Y0 + 290 + 28 + 270 + 24, w: GEN, f: 24, renk: R.soluk });
}

// 12 · Veri kalitesi
{
  const s = slayt("kalite", "onisleme", "ALT", "Her yöntemin etkisi: veri kalitesi", "Önce / sonra karşılaştırması");
  tablo(s, [
    ["Özellik", "Önce", "Sonra", "Yöntem"],
    ["Eksik yaş", "110.762", "0", "Aykırı → NaN, ülke medyanıyla doldurma"],
    ["Aykırı yaş", "1.248", "0", "Alan kuralı (5–100) → doldurma"],
    ["Hatalı yayın yılı", "4.644", "0", "Düzeltme + yazar → yayınevi → genel"],
    ["Farklı ülke yazımı", "708", "204", "Eşleme tablosu + pycountry"],
    ["HTML kodlu metin hücresi", "20.956", "0", "html.unescape"],
    ["Bozuk karakterli metin hücresi", "10.515", "675", "ftfy + çift kat onarım"],
    ["Geçersiz ISBN (Ratings)", "10.798", "9.102", "Kanıta dayalı ISBN onarımı"],
    ["Aynı kitabın fazladan ISBN'i", "25.403", "0", "Entity identification (kitap_id)"],
    ["Eğitimdeki kitap", "158.852", "147.386", "Entity identification"],
    ["Eğitim kaydı (modele giren)", "346.936", "345.990", "Sızıntı (346) + tekrar ortalaması (600)"],
    ["Toplam puan kaydı (0'lar dahil)", "1.149.780", "1.149.780", "Hiç puan silinmedi"],
  ], { y: Y0, colW: [0.32, 0.14, 0.14, 0.40], sag: [1, 2], ara: [11], f: 24, satirH: 52 });
  yaz(s, "Silinen kayıtlar: 314 tekrarlanan kitap kaydı (ISBN'de x/X farkı) ve 346 sızıntılı eğitim satırı; gerekçeleriyle 03_silme_raporu.csv'de.",
    { x: X0, y: 1080 - 64 - 36, w: GEN - 160, h: 36, f: 24, renk: R.soluk });
}

// 13 · Doğrulama
{
  const s = slayt("dogrulama", "onisleme", "ACIK", "Her yöntemin etkisi: model", "Model kararları doğrulama setinde seçildi");
  yaz(s, "Eğitim setinin %10'u doğrulama için ayrıldı. Test seti hiçbir seçimde kullanılmadı.", { x: X0, y: Y0, w: GEN, f: 28 });
  const kw = (GEN - 64) / 2, sagX = X0 + kw + 64, y = Y0 + 41 + 32;
  yaz(s, "Seyrek filtre (en az puan sayısı)", { x: X0, y, w: kw, h: 44, f: 34, kalin: true, renk: R.koyu });
  tablo(s, [["Kullanıcı, kitap", "Kalan veri", "RMSE"], ["1, 1 (filtre yok)", "%100", "1,648 ← seçildi"], ["3, 1", "%82", "1,658"], ["5, 1", "%75", "1,666"],
    ["1, 2", "%69", "1,668"], ["1, 5", "%45", "1,699"], ["5, 5", "%29", "1,726"]],
  { x: X0, y: y + 56, w: kw, colW: [0.44, 0.22, 0.34], sag: [1, 2], secili: [1], f: 24, satirH: 50 });
  yaz(s, "Puan normalizasyonu", { x: sagX, y, w: kw, h: 44, f: 34, kalin: true, renk: R.koyu });
  tablo(s, [["Yöntem", "RMSE"], ["Yok", "1,648 ← seçildi"], ["Z-Score", "1,680"], ["Min-Max", "1,685"], ["Ortalama merkezleme", "1,693"], ["Ondalık ölçekleme", "2,753"]],
    { x: sagX, y: y + 56, w: kw, colW: [0.6, 0.4], sag: [1], secili: [1], f: 24, satirH: 50 });
  yaz(s, "SVD++'ın kullanıcı/kitap sapma terimleri normalizasyonun işini zaten yapıyor; filtre ise veriyi azaltıp daha çok test satırını soğuk başlangıca itiyor. Baskı birleştirme kararı burada test edilmemişti → Ek Deney 3.",
    { x: X0, y: y + 56 + 7 * 50 + 28, w: GEN, f: 24 });
}

// 14 · Deney II
{
  const s = slayt("deney2", "deney2", "ALT", "Deney II sonuçları ve karşılaştırma", "Ön işlenmiş veri: fark binde birler düzeyinde");
  tablo(s, [
    ["Tohum 42", "RMSE", "MAE", "P@10", "R@10", "F1@10", "NDCG@10"],
    ["Deney I", "1,6570", "1,2746", "0,6914", "0,7051", "0,6982", "0,9647"],
    ["Deney II", "1,6585", "1,2762", "0,6904", "0,7035", "0,6968", "0,9648"],
    ["Fark (II − I)", "+%0,09", "+%0,12", "−%0,15", "−%0,23", "−%0,19", "+%0,01"],
  ], { y: Y0, colW: [0.22, 0.13, 0.13, 0.13, 0.13, 0.13, 0.13], sag: [1, 2, 3, 4, 5, 6], ara: [3], satirH: 54 });
  gorsel(s, "04_metrik_karsilastirma", { y: Y0 + 4 * 54 + 32, w: 1320, h: 330, ortala: true, alt: "Deney I ve Deney II'nin tüm metrikleri yan yana çubuklarla; iki deneyin çubukları gözle ayırt edilemeyecek kadar eşit." });
}

// 15 · Tohum analizi
{
  const s = slayt("tohum", "deney2", "ACIK", "Karşılaştırma: fark gerçek mi?", "10 tohum ve bootstrap ile istatistiksel test");
  gorsel(s, "04_tohum_analizi", { y: Y0, w: 1440, h: 360, ortala: true, alt: "10 farklı tohumla RMSE, MAE ve F1@10: Deney II'nin noktaları Deney I'in noktalarından ayrık; RMSE ve MAE'de biraz yukarıda, F1@10'da biraz aşağıda." });
  kartlar(s, [
    { baslik: "Eğitimin rastgeleliği", metin: "10 tohum ortalaması: RMSE 1,6572 → 1,6605 (+0,0033). Tohumlar arası std 0,0012. Welch p < 0,0001: fark tutarlı." },
    { baslik: "Test örneklemi", metin: "Bootstrap %95 GA [−0,0022; +0,0049] sıfırı içeriyor; Wilcoxon p = 0,64. Başka bir test örneğinde fark ters çıkabilirdi.", renk: "mavi" },
    { baslik: "Yorum", metin: "Deney II çok az ama tutarlı biçimde kötü; etki %0,2, pratikte önemsiz. Tek tohumla bakılsaydı fark yarısı kadar görünürdü." },
  ], { y: Y0 + 360 + 32, h: 290 });
}

// 16 · Farkın kaynağı
{
  const s = slayt("kaynak", "deney2", "ALT", "Karşılaştırma: farkın kaynağı", "Fark, baskıları birleştirmekten geliyor");
  tablo(s, [
    ["Test satırı grubu (tohum 42)", "Satır", "RMSE I", "RMSE II", "Farka katkı"],
    ["Bilinen kitap, baskıları birleştirilmiş", "19.534", "1,6471", "1,6532", "%94"],
    ["Bilinen kitap, tek baskılı", "31.594", "1,6349", "1,6368", "%45"],
    ["Deney I'de yeni, Deney II'de tanınan *", "2.240", "1,6933", "1,6907", "−%5"],
    ["Sızıntılı satırlar (Ek Deney 2)", "326", "1,8047", "1,7933", "−%3"],
  ], { y: Y0, colW: [0.44, 0.12, 0.14, 0.14, 0.16], sag: [1, 2, 3, 4], secili: [1], f: 24, satirH: 50 });
  const kw = (GEN - 64) / 2, sagX = X0 + kw + 64, y = Y0 + 5 * 50 + 32;
  gorsel(s, "04_baski_permutasyon", { x: X0, y, w: 760, h: 304, alt: "Permütasyon testi: rastgele karıştırılmış baskı etiketleriyle elde edilen 50 değerin hepsi, gerçek etiketlerle elde edilen değerin solunda kalıyor." });
  yaz(s, "Neden?", { x: sagX, y: y + 40, w: kw, h: 44, f: 34, kalin: true, renk: R.koyu });
  yaz(s, "Aynı eserin baskıları gerçekten biraz farklı puan alıyor: fark rastgele beklenenden %4,3 fazla, 50 permütasyonun hiçbiri ulaşamadı (p ≤ 0,02). Birleştirme bu baskıya özgü bilgiyi sildi.",
    { x: sagX, y: y + 96, w: kw, f: 28 });
  yaz(s, "* Tek tohum; 10 tohumda bu grupta kazanç yok: 1,6936 → 1,6964, p = 0,32.", { x: X0, y: 1080 - 64 - 36, w: GEN - 160, h: 36, f: 24, renk: R.soluk });
}

// 17 · Ek Deney 1
{
  const s = slayt("ek1", "ek", "ACIK", "Ek Deney 1", "0'lar puan sayılsaydı model çökerdi");
  yaz(s, "Deney I'in eğitimine 716.109 sıfır puan eklendi (ölçek 0–10); test seti aynı.", { x: X0, y: Y0, w: GEN, f: 28 });
  gorsel(s, "05_ek1_sifirlar", { y: Y0 + 41 + 24, w: 1250, h: 385, ortala: true, alt: "Solda tahmin dağılımları: sıfırlı model tahminleri 3 civarında, Deney I tahminleri 7–8 civarında. Sağda RMSE ve MAE: sıfırlı modelde 5,06 ve 4,43, Deney I'de 1,66 ve 1,27." });
  kartlar(s, [
    { sayi: "5,06", metin: "RMSE (Deney I: 1,66); herkese ortalama söyleyen yöntemden (1,85) bile kötü" },
    { sayi: "3,33", metin: "ortalama tahmin; gerçek test ortalaması 7,60", renk: "mavi" },
    { sayi: "~40 dk", metin: "eğitim süresi (Deney I: ~4 dk)" },
  ], { y: Y0 + 41 + 24 + 385 + 28, h: 200 });
}

// 18 · Ek Deney 2
{
  const s = slayt("ek2", "ek", "ALT", "Ek Deney 2", "Silmeseydik ne olurdu?");
  yaz(s, "Aynı test, üç eğitim seti: A silmesiz · B sadece sızıntı silindi · C tam ön işleme (Deney II).", { x: X0, y: Y0, w: GEN, f: 28 });
  gorsel(s, "05_ek2_silmenin_etkisi", { y: Y0 + 41 + 24, w: 1250, h: 385, ortala: true, alt: "Solda üç varyantın RMSE'si: A 1,6591, B 1,6578, C 1,6585. Sağda sızıntılı 326 test satırında RMSE: A 1,55, B 1,92, C 1,79; diğer satırlarda üçü aynı." });
  kartlar(s, [
    { baslik: "Genelde fark yok", metin: "RMSE 1,6591 / 1,6578 / 1,6585. Silinen 946 satır, eğitimin %0,27'si." },
    { baslik: "Sızıntılı 326 satır", metin: "Silmesiz model 1,55; sızıntı silinince 1,79–1,92. Model cevabı eğitimde görmüştü.", renk: "mavi" },
    { baslik: "Sonuç", metin: "Sızıntı silme performans için değil, deneyin geçerliliği için yapıldı." },
  ], { y: Y0 + 41 + 24 + 385 + 28, h: 200 });
}

// 19 · Ek Deney 3
{
  const s = slayt("ek3", "ek", "ACIK", "Ek Deney 3", "Baskıları birleştirmeli mi? Doğrulamayla karar");
  gorsel(s, "05_ek3_test", { y: Y0, w: 1400, h: 346, ortala: true, alt: "10 tohumla test sonuçları: RMSE'de Deney I ve ayrı baskı varyantı aynı düzeyde, birleştiren Deney II yukarıda; F1@10'da ayrı baskı en yüksek, Deney II en düşük." });
  kartlar(s, [
    { baslik: "1 · Karar: doğrulamada", metin: "3 tohum ortalaması: birleştir 1,6564, ayrı baskı 1,6531 → ayrı baskı seçildi. Test setine bakılmadı." },
    { baslik: "2 · Test: II düzeldi", metin: "10 tohum: 1,6605 → 1,6577 (p = 0,0009). Birleştirilmiş kitaplarda kayıp tamamen geri geldi.", renk: "mavi" },
    { baslik: "3 · Ham veriyle aynı", metin: "Deney I 1,6572: RMSE'de fark yok (p = 0,49). Sıralama metriklerinde binde 1'lik, önemsiz artış." },
  ], { y: Y0 + 346 + 32, h: 270 });
}

// 20 · Özet (koyu)
{
  const s = slayt("ozet", "ek", "KOYU", "Karşılaştırma özeti", "Ön işlemenin etkisi tek tabloda");
  tablo(s, [
    ["Deney", "Eğitim verisi", "RMSE (tohum 42)", "RMSE (10 tohum)"],
    ["Ek Deney 1", "Ham, 0'lar puan sayıldı", "5,0641", "tek tohum*"],
    ["Deney I", "Ham, sadece 0'lar ayrıldı", "1,6570", "1,6572 ± 0,0012"],
    ["Deney II", "Tam ön işleme, baskılar birleşik", "1,6585", "1,6605 ± 0,0013"],
    ["Ek Deney 3", "Ön işleme, baskılar ayrı", "1,6601", "1,6577 ± 0,0017"],
  ], { y: Y0, colW: [0.22, 0.40, 0.16, 0.22], sag: [2, 3], secili: [2, 4], koyuZemin: true, satirH: 56 });
  const y = Y0 + 5 * 56 + 48;
  yaz(s, "En kritik adım 0'ları doğru yorumlamaktı: RMSE 5,06 → 1,66.", { x: X0, y, w: GEN, f: 32, renk: R.acik });
  yaz(s, "Diğer adımlar veri kalitesini ve deneyin geçerliliğini artırdı, ama SVD++'ın puan tahmin başarısını değiştirmedi. Aynı test seti, aynı parametreler; ± tohumlar arası standart sapma.",
    { x: X0, y: y + 62, w: GEN, f: 28, renk: R.koyuMetin });
  yaz(s, "* Ek Deney 1 yalnız tohum 42 ile eğitildi (~40 dk). Fark 3,4 puan; tohumlar arası oynama ±0,002'nin altında, sonucu değiştirmez.",
    { x: X0, y: y + 62 + 100, w: GEN, f: 22, renk: R.acik });
}

// 21 · Kod
{
  const s = slayt("kod", "son", "ACIK", "Kodun önemli bölümleri", "Model sabit, değişen sadece veri");
  yaz(s, "src/ortak.py · iki deney de aynı fonksiyonla eğitiliyor (kısaltılmış)", { x: X0, y: Y0, w: GEN, h: 36, f: 24, kalin: true, renk: R.mavi });
  const h1 = kod(s, [
    ["MODEL_PARAMETRELERI = dict(n_factors=20, n_epochs=20, lr_all=0.007, reg_all=0.02, random_state=42)"],
    ['veri = Dataset.load_from_df(egitim_df[["User-ID", "ISBN", "puan"]], Reader(rating_scale=(1, 10)))'],
    ["model = SVDpp(**MODEL_PARAMETRELERI)"],
    ["model.fit(veri.build_full_trainset())        ", "# tüm eğitim verisi modele verilir"],
  ], { y: Y0 + 46, f: 22 });
  const y2 = Y0 + 46 + h1 + 24;
  yaz(s, "src/temizlik.py · kanıta dayalı ISBN onarımı (kısaltılmış)", { x: X0, y: y2, w: GEN, h: 36, f: 24, kalin: true, renk: R.mavi });
  kod(s, [
    ["def isbn_onar(s, katalog):   ", "# düzeltme sadece sonuç Books kataloğunda varsa kabul edilir"],
    ['    temiz = re.sub(r"[^0-9X]", "", s.upper())      ', "# x → X; nokta, tire, boşluk silinir"],
    ['    if s in katalog: return s, "değişmedi"'],
    ['    if temiz in katalog: return temiz, "karakter temizliği"'],
    ['    if len(temiz) == 9 and "0" + temiz in katalog: return "0" + temiz, "baştaki 0 eklendi"'],
    ['    if len(temiz) == 13 and temiz.startswith("978") and isbn13_to_10(temiz) in katalog:'],
    ['        return isbn13_to_10(temiz), "ISBN-13 → ISBN-10"'],
    ['    return s.upper(), "düzeltilemedi"'],
  ], { y: y2 + 46, f: 22 });
}

// 22 · Sonuç
{
  const s = slayt("sonuc", "son", "ALT", "Sonuç", "Ne öğrendik?");
  liste(s, [
    "**Veri kalitesi arttı, RMSE değişmedi.** Eksik yaş, bozuk metin, hatalı ISBN ve tekrar eden kitaplar düzeldi; tahmin başarısı aynı kaldı.",
    "**SVD++ sadece (kullanıcı, kitap, puan) görüyor.** Yaş, ülke, yıl modele girmiyor; asıl sınır verinin %99,997 seyrekliği.",
    "**En kritik adım 0'ları ayırmaktı.** Sızıntı kontrolü ise performans için değil, deneyin geçerliliği için gerekliydi.",
    "**Modeli etkileyen her karar doğrulanmalı.** Doğrulanmamış baskı birleştirme sonucu biraz kötüleştirdi; doğrulamayla düzeltilince ham veriyle aynı oldu.",
    "**Tek tohum yanıltabilir.** 10 tohum ve bootstrap ile hem eğitimin hem test örnekleminin rastgeleliği ölçüldü.",
  ], { x: X0, y: Y0, w: GEN, h: 650, f: 30, aralik: 22, numarali: true });
}

// 23 · Katkılar
{
  const s = slayt("katki", "son", "ACIK", "Ekip", "Üyelerin katkıları");
  const kw = (GEN - 32) / 2, h = 952 - Y0;
  [["[Öğrenci 1 Ad Soyad]", "[Katkılar: ör. veri keşfi, istatistiksel analiz, görselleştirme, Deney I]", "vurgu"],
    ["[Öğrenci 2 Ad Soyad]", "[Katkılar: ör. ön işleme, benzerlik ölçüleri, Deney II, ek deneyler]", "mavi"]].forEach(([ad, katki, renk], i) => {
    const x = X0 + i * (kw + 32);
    kart(s, { x, y: Y0, w: kw, h, renk, baslik: ad, metin: "[Numara]" });
    s.addText(katki, { x: IN(x + 32), y: IN(Y0 + 160), w: IN(kw - 64), h: IN(h - 200), fontSize: PT(24), color: R.soluk, valign: "top",
      margin: 8, line: { color: "5D6878", width: 1.5, dashType: "dash" }, isTextBox: true, objectName: "yer-tutucu" });
  });
}

// 24 · Kaynakça
{
  const s = slayt("kaynakca", "son", "ALT", "Kaynakça", "Kaynaklar");
  liste(s, [
    "Ziegler, C.-N., McNee, S. M., Konstan, J. A., Lausen, G. (2005). Improving recommendation lists through topic diversification. WWW '05, 22–32.",
    "Book-Crossing veri seti, Kaggle: kaggle.com/datasets/arashnic/book-recommendation-dataset",
    "Koren, Y. (2008). Factorization meets the neighborhood: a multifaceted collaborative filtering model. KDD '08, 426–434.",
    "Hug, N. (2020). Surprise: A Python library for recommender systems. Journal of Open Source Software, 5(52), 2174.",
    "Han, J., Kamber, M., Pei, J. (2011). Data Mining: Concepts and Techniques (3. baskı). Morgan Kaufmann.",
    "Gower, J. C. (1971). A general coefficient of similarity and some of its properties. Biometrics, 27(4), 857–871.",
    "Efron, B., Tibshirani, R. J. (1993). An Introduction to the Bootstrap. Chapman & Hall.",
    "Pedregosa, F. vd. (2011). Scikit-learn: Machine learning in Python. JMLR, 12, 2825–2830.",
    "Kütüphaneler: pandas, NumPy, SciPy, scikit-learn, Surprise, ftfy, pycountry, networkx, matplotlib, seaborn.",
  ], { x: X0, y: Y0, w: GEN, h: 650, f: 24, aralik: 10 });
}

// ---------------------------------------------------------------- yaz
// pptxgenjs temaya Office'in renklerini yazar; şema renkleri (R.vurgu vb.) ancak bu adımdan sonra bizim renklerimiz olur.
async function temayiYaz(dosya) {
  const JSZip = require(require.resolve("jszip", { paths: [require.resolve("pptxgenjs")] }));
  const zip = await JSZip.loadAsync(fs.readFileSync(dosya));
  const yer = "ppt/theme/theme1.xml";
  const SIRA = ["dk1", "lt1", "dk2", "lt2", "accent1", "accent2", "accent3", "accent4", "accent5", "accent6", "hlink", "folHlink"];
  const sema = `<a:clrScheme name="${THEME.name}">` + SIRA.map((k) => `<a:${k}><a:srgbClr val="${THEME.colors[k]}"/></a:${k}>`).join("") + "</a:clrScheme>";
  const xml = (await zip.file(yer).async("string")).replace(/<a:clrScheme\b[\s\S]*?<\/a:clrScheme>/, () => sema);
  if (!xml.includes(sema)) throw new Error("tema renk şeması bulunamadı");
  zip.file(yer, xml);
  // Yeniden paketlerken klasör girdilerini almıyoruz: bulut klasörlerinde (OneDrive) açılmayı bozabiliyorlar.
  const temiz = new JSZip();
  for (const [ad, girdi] of Object.entries(zip.files)) if (!girdi.dir) temiz.file(ad, await girdi.async("nodebuffer"), { createFolders: false });
  fs.writeFileSync(dosya, await temiz.generateAsync({ type: "nodebuffer", compression: "DEFLATE" }));
}

(async () => {
  await pres.writeFile({ fileName: CIKTI });
  await temayiYaz(CIKTI);
  console.log("yazıldı:", CIKTI);
})();
