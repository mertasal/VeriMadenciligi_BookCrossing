"""
"SVD++ bu proje için doğru seçim miydi?" sorusuna sayıyla cevap. Üç model karşılaştırılır:

  - BaselineOnly : sadece r̂ = μ + b_u + b_i  (faktör yok). Rastgelelik içermez, bir kez eğitilir.
  - SVD          : r̂ = μ + b_u + b_i + q_iᵀ p_u. SVD++ ile AYNI parametreler (20 faktör, 20 tur, lr 0,007,
                   reg 0,02) ve aynı tohumlar. SVD++'tan tek farkı örtük geri bildirim terimi (y_j) yok.
  - SVD++        : projenin modeli.

Üç soru, üç veri:
  1. Doğrulama : Deney I eğitiminin içinden ayrılan doğrulama setinde hangi model iyi? (test seti kullanılmaz)
  2. Deney I   : aynı soru test setinde (ham veri).
  3. Deney II ve "ayrı baskı" (Ek Deney 3'ün son süreci): ön işlemenin etkisi SVD'de de SVD++'taki gibi mi?

SVD++'ın test sonuçları yeniden eğitilmez: 04 (tohum_analizi) ve 05 (ek_deney3) önbelleklerinden okunur.
Her eğitimin sonucu diske yazılır (data/processed/06_model); yarıda kesilirse sadece eksikler yapılır.

Komut satırından: python -m src.model_karsilastirma
"""
import json
import time

import numpy as np
import pandas as pd
from scipy import stats
from surprise import SVD, BaselineOnly, Dataset, Reader

from src import ek_deney3, ortak, tohum_analizi

KLASOR = ortak.ISLENMIS / "06_model"
TABLO = ortak.PROJE / "outputs" / "tables"
TOHUMLAR = tohum_analizi.TOHUMLAR                 # test için 10 tohum (04 ile aynı)
DOGRULAMA_TOHUMLARI = [42, 1, 2]                  # doğrulama için 3 tohum (03 ve Ek Deney 3 ile aynı)
MODELLER = ["BaselineOnly", "SVD", "SVD++"]
VERILER = ["Doğrulama", "Deney I", "Deney II", "Ayrı baskı"]


def veriyi_hazirla(veri):
    """(eğitim tablosu, değerlendirme tablosu, kullanıcı kolonu, kitap kolonu) döndürür.

    Değerlendirme tablosu puan_id'ye göre sıralıdır; böylece aynı satırların tahminleri yan yana karşılaştırılabilir.
    """
    if veri == "Doğrulama":
        egitim, _ = ortak.bolmeyi_oku()                       # sadece Deney I'in EĞİTİM kısmı
        egitim, degerlendirme = ortak.dogrulama_bol(egitim)   # %10'u doğrulama (tohum 42)
        return egitim, degerlendirme.sort_values("puan_id"), "User-ID", "ISBN"
    if veri == "Deney I":
        egitim, test = ortak.bolmeyi_oku()
        return egitim, test.sort_values("puan_id"), "User-ID", "ISBN"
    if veri == "Deney II":
        k = {"kullanici_id": str, "kitap_id": str}
        egitim = pd.read_csv(ortak.ISLENMIS / "egitim_islenmis.csv", dtype=k)
        test = pd.read_csv(ortak.ISLENMIS / "test_islenmis.csv", dtype=k)
        return egitim, test.sort_values("puan_id"), "kullanici_id", "kitap_id"
    # "Ayrı baskı": Ek Deney 3'te doğrulamanın seçtiği süreç (ön işleme var, baskılar birleştirilmez)
    egitim, test = ek_deney3.satirlari_hazirla()
    return ek_deney3.birlestir(egitim, "isbn_onarilmis"), test, "kullanici_id", "isbn_onarilmis"


def _egit(model_adi, tohum, egitim, kullanici, kitap):
    """İstenen modeli eğitir; (model, saniye) döndürür."""
    if model_adi == "SVD++":
        return ortak.svdpp_egit(egitim, kullanici=kullanici, kitap=kitap, tohum=tohum)
    reader = Reader(rating_scale=(1, 10))
    trainset = Dataset.load_from_df(egitim[[kullanici, kitap, "puan"]], reader).build_full_trainset()
    if model_adi == "BaselineOnly":
        model = BaselineOnly(verbose=False)          # varsayılan: ALS, 10 tur, reg_u=15, reg_i=10
    else:
        parametreler = dict(ortak.MODEL_PARAMETRELERI)   # SVD++ ile birebir aynı ayarlar
        parametreler["random_state"] = tohum
        model = SVD(**parametreler)
    bas = time.time()
    model.fit(trainset)
    return model, time.time() - bas


def _dosya(veri, model_adi, tohum):
    return KLASOR / f"{veri.replace(' ', '_')}_{model_adi}_{tohum}"


def tek_egitim(veri, model_adi, tohum):
    """Bir modeli bir veriyle ve bir tohumla eğitir; metrikleri (.json) ve tahminleri (.npy) diske yazar."""
    egitim, degerlendirme, kullanici, kitap = veriyi_hazirla(veri)
    model, sure = _egit(model_adi, tohum, egitim, kullanici, kitap)
    tahmin = ortak.tahmin_et(model, degerlendirme, kullanici=kullanici, kitap=kitap)
    m = ortak.tum_metrikler(tahmin)
    m.update({"veri": veri, "model": model_adi, "tohum": tohum, "Eğitim süresi (sn)": sure})
    yol = _dosya(veri, model_adi, tohum)
    np.save(yol.with_suffix(".npy"), np.array([p.est for p in tahmin]))
    yol.with_suffix(".json").write_text(json.dumps(m, ensure_ascii=False), encoding="utf-8")
    print(f"  {veri} · {model_adi} · tohum {tohum}: RMSE {m['RMSE']:.4f} ({sure:.0f} sn)", flush=True)
    return m


def egitimler():
    """Bu betiğin yaptığı (veri, model, tohum) listesi. BaselineOnly rastgele değil: tek eğitim yeter.
    SVD++'ın test sonuçları 04/05 önbelleklerinde olduğu için burada sadece doğrulamada eğitilir."""
    liste = []
    for veri in VERILER:
        tohumlar = DOGRULAMA_TOHUMLARI if veri == "Doğrulama" else TOHUMLAR
        liste.append((veri, "BaselineOnly", 42))
        liste += [(veri, "SVD", t) for t in tohumlar]
        if veri == "Doğrulama":
            liste += [(veri, "SVD++", t) for t in tohumlar]
    return liste


def calistir():
    """Eksik eğitimleri SIRAYLA yapar (bellek yetsin diye paralel değil), sonra tabloları yazar.
    Hızlı modeller önce: SVD++ doğrulama eğitimleri (her biri birkaç dakika) en sona kalır."""
    KLASOR.mkdir(parents=True, exist_ok=True)
    sirali = sorted(egitimler(), key=lambda e: e[1] == "SVD++")
    for veri, model_adi, tohum in sirali:
        if not _dosya(veri, model_adi, tohum).with_suffix(".json").exists():
            tek_egitim(veri, model_adi, tohum)
    return tablolari_yaz()


def sonuclari_oku():
    """Tüm sonuçları tek tabloda ve tüm tahminleri tek sözlükte toplar: {(veri, model, tohum): dizi}."""
    satirlar, tahminler = [], {}
    for veri, model_adi, tohum in egitimler():
        yol = _dosya(veri, model_adi, tohum)
        satirlar.append(json.loads(yol.with_suffix(".json").read_text(encoding="utf-8")))
        tahminler[(veri, model_adi, tohum)] = np.load(yol.with_suffix(".npy"))
    # SVD++ test sonuçları: Deney I ve II tohum analizinden (04), ayrı baskı Ek Deney 3'ten (05)
    svdpp, svdpp_tahmin = tohum_analizi.sonuclari_oku()
    for _, r in svdpp.iterrows():
        satirlar.append({**r.drop("deney").to_dict(), "veri": r["deney"], "model": "SVD++"})
        tahminler[(r["deney"], "SVD++", r["tohum"])] = svdpp_tahmin[(r["deney"], r["tohum"])]
    for t in ek_deney3.TEST_TOHUMLARI:
        yol = ek_deney3._dosya("test", "ayri_baski", t)
        m = json.loads(yol.with_suffix(".json").read_text(encoding="utf-8"))
        satirlar.append({**m, "veri": "Ayrı baskı", "model": "SVD++"})
        tahminler[("Ayrı baskı", "SVD++", t)] = np.load(yol.with_suffix(".npy"))
    return pd.DataFrame(satirlar), tahminler


def _welch(a, b):
    """İki grup RMSE'si için Welch t testi; (fark, t, p)."""
    t, p = stats.ttest_ind(a, b, equal_var=False)
    return a.mean() - b.mean(), t, p


def tablolari_yaz():
    hepsi, tahminler = sonuclari_oku()
    metrikler = ["RMSE", "MAE", "Precision@10", "Recall@10", "NDCG@10", "Eğitim süresi (sn)"]

    # 1) Her (veri, model) için ortalama ve standart sapma (BaselineOnly'de tek değer → std yok)
    ozet = hepsi.groupby(["veri", "model"])[metrikler].agg(["mean", "std"]).round(4)
    ozet.columns = [f"{a} {'ort' if b == 'mean' else 'std'}" for a, b in ozet.columns]
    ozet.insert(0, "eğitim sayısı", hepsi.groupby(["veri", "model"]).size())
    ozet = ozet.reindex([(v, m) for v in VERILER for m in MODELLER])
    ozet.to_csv(TABLO / "06_model_karsilastirma.csv", encoding="utf-8-sig")

    # 2) Testler. a) Model farkı (doğrulama ve Deney I'de SVD − SVD++)
    #             b) Ön işlemenin etkisi her modelde (Deney II − Deney I, Ayrı baskı − Deney I)
    rmse = lambda v, m: hepsi.loc[(hepsi["veri"] == v) & (hepsi["model"] == m), "RMSE"]
    testler = []
    for v in ["Doğrulama", "Deney I"]:
        testler.append(("model", v, "SVD − SVD++", *_welch(rmse(v, "SVD"), rmse(v, "SVD++"))))
    for m in ["SVD", "SVD++"]:
        for v in ["Deney II", "Ayrı baskı"]:
            testler.append(("ön işleme", m, f"{v} − Deney I", *_welch(rmse(v, m), rmse("Deney I", m))))
    testler = pd.DataFrame(testler, columns=["soru", "veri / model", "karşılaştırma", "fark", "t", "p"])
    testler.to_csv(TABLO / "06_model_testi.csv", index=False, encoding="utf-8-sig")

    # 3) Soğuk başlangıç kırılımı (Deney I testi): test satırını kullanıcı/kitap eğitimde var mı diye 4 gruba ayır
    egitim, test, _, _ = veriyi_hazirla("Deney I")
    k_var = test["User-ID"].isin(set(egitim["User-ID"])).values
    i_var = test["ISBN"].isin(set(egitim["ISBN"])).values
    grup = np.select([k_var & i_var, k_var & ~i_var, ~k_var & i_var],
                     ["ikisi de biliniyor", "sadece kullanıcı", "sadece kitap"], "ikisi de yeni")
    gercek = test["puan"].values
    satirlar = []
    for g in ["ikisi de biliniyor", "sadece kullanıcı", "sadece kitap", "ikisi de yeni"]:
        maske = grup == g
        satir = {"grup": g, "satır payı (%)": 100 * maske.mean()}
        for m in MODELLER:
            # DİKKAT: tahminlerin ortalaması alınmaz (o bir topluluk modeli olur ve tek modelden iyi çıkar);
            # her tohumun grup RMSE'si ayrı hesaplanıp sonra ortalanır.
            diziler = [d for (v, mm, _), d in tahminler.items() if v == "Deney I" and mm == m]
            satir[f"{m} RMSE"] = np.mean([np.sqrt(np.mean((d[maske] - gercek[maske]) ** 2)) for d in diziler])
        satirlar.append(satir)
    soguk = pd.DataFrame(satirlar).round(4)
    soguk.to_csv(TABLO / "06_model_soguk_baslangic.csv", index=False, encoding="utf-8-sig")

    with pd.option_context("display.width", 250, "display.max_columns", 30):
        print(ozet[["eğitim sayısı", "RMSE ort", "RMSE std", "MAE ort", "Eğitim süresi (sn) ort"]].to_string(),
              testler.to_string(index=False), soguk.to_string(index=False), sep="\n\n")
    return ozet, testler, soguk


if __name__ == "__main__":
    calistir()
