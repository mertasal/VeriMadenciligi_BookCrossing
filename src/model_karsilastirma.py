"""
"SVD++ bu proje için doğru seçim miydi?" sorusuna sayıyla cevap: Deney I'in AYNI eğitim/test bölmesinde
iki basit modeli daha çalıştırır ve SVD++'ın 10 tohumluk sonuçlarıyla karşılaştırır.

  - BaselineOnly : sadece r̂ = μ + b_u + b_i  (faktör yok). Rastgelelik içermez, bir kez eğitilir.
  - SVD          : r̂ = μ + b_u + b_i + q_iᵀ p_u. SVD++ ile AYNI parametreler (20 faktör, 20 tur, lr 0,007,
                   reg 0,02) ve aynı 10 tohum. SVD++'tan tek farkı örtük geri bildirim terimi (y_j) yok.

Her eğitimin sonucu diske yazılır (data/processed/06_model); yarıda kesilirse sadece eksikler yapılır.
SVD++ sonuçları yeniden eğitilmez, src/tohum_analizi'nin önbelleğinden okunur.

Komut satırından: python -m src.model_karsilastirma
"""
import json
import time

import numpy as np
import pandas as pd
from scipy import stats
from surprise import SVD, BaselineOnly, Dataset, Reader

from src import ortak, tohum_analizi

KLASOR = ortak.ISLENMIS / "06_model"
TABLO = ortak.PROJE / "outputs" / "tables"


def _egit(model_adi, tohum, egitim):
    """İstenen modeli Deney I eğitim verisiyle eğitir; (model, saniye) döndürür."""
    reader = Reader(rating_scale=(1, 10))
    trainset = Dataset.load_from_df(egitim[["User-ID", "ISBN", "puan"]], reader).build_full_trainset()
    if model_adi == "BaselineOnly":
        model = BaselineOnly(verbose=False)          # varsayılan: ALS, 10 tur, reg_u=15, reg_i=10
    else:
        parametreler = dict(ortak.MODEL_PARAMETRELERI)   # SVD++ ile birebir aynı ayarlar
        parametreler["random_state"] = tohum
        model = SVD(**parametreler)
    bas = time.time()
    model.fit(trainset)
    return model, time.time() - bas


def tek_egitim(model_adi, tohum):
    """Bir modeli bir tohumla eğitir, test eder; metrikleri (.json) ve tahminleri (.npy) diske yazar."""
    egitim, test = ortak.bolmeyi_oku()
    test = test.sort_values("puan_id")              # SVD++ önbelleğiyle aynı satır sırası
    model, sure = _egit(model_adi, tohum, egitim)
    tahmin = ortak.tahmin_et(model, test)
    m = ortak.tum_metrikler(tahmin)
    m.update({"model": model_adi, "tohum": tohum, "Eğitim süresi (sn)": sure})
    yol = KLASOR / f"{model_adi}_{tohum}"
    np.save(yol.with_suffix(".npy"), np.array([p.est for p in tahmin]))
    yol.with_suffix(".json").write_text(json.dumps(m, ensure_ascii=False), encoding="utf-8")
    print(f"  {model_adi} tohum {tohum}: RMSE {m['RMSE']:.4f} ({sure:.0f} sn)", flush=True)
    return m


def egitimler():
    """Yapılacak (model, tohum) listesi. BaselineOnly rastgele değil: tek eğitim yeter."""
    return [("BaselineOnly", 42)] + [("SVD", t) for t in tohum_analizi.TOHUMLAR]


def calistir():
    """Eksik eğitimleri SIRAYLA yapar (bellek yetsin diye paralel değil), sonra tabloları yazar."""
    KLASOR.mkdir(parents=True, exist_ok=True)
    for model_adi, tohum in egitimler():
        if not (KLASOR / f"{model_adi}_{tohum}.json").exists():
            tek_egitim(model_adi, tohum)
    return tablolari_yaz()


def tablolari_yaz():
    """Üç modelin metrik özetini, SVD++ ile Welch testini ve soğuk başlangıç kırılımını kaydeder."""
    # 1) Tüm sonuçları tek tabloda topla: SVD++ (Deney I) tohum önbelleğinden, diğerleri 06_model'den
    svdpp, svdpp_tahmin = tohum_analizi.sonuclari_oku()
    svdpp = svdpp[svdpp["deney"] == "Deney I"].drop(columns="deney").assign(model="SVD++")
    digerleri = pd.DataFrame([json.loads((KLASOR / f"{m}_{t}.json").read_text(encoding="utf-8"))
                              for m, t in egitimler()])
    hepsi = pd.concat([digerleri, svdpp], ignore_index=True)

    # 2) Model başına ortalama ve standart sapma (BaselineOnly'de tek değer → std yok)
    metrikler = ["RMSE", "MAE", "Precision@10", "Recall@10", "NDCG@10", "Eğitim süresi (sn)"]
    ozet = hepsi.groupby("model")[metrikler].agg(["mean", "std"]).round(4)
    ozet.columns = [f"{a} {'ort' if b == 'mean' else 'std'}" for a, b in ozet.columns]
    ozet.insert(0, "eğitim sayısı", hepsi.groupby("model").size())
    ozet = ozet.loc[["BaselineOnly", "SVD", "SVD++"]]
    ozet.to_csv(TABLO / "06_model_karsilastirma.csv", encoding="utf-8-sig")

    # 3) SVD ile SVD++ farkı tesadüf mü? 10'ar tohumun RMSE'si üzerinde Welch t testi
    a = hepsi.loc[hepsi["model"] == "SVD", "RMSE"]
    b = hepsi.loc[hepsi["model"] == "SVD++", "RMSE"]
    t, p = stats.ttest_ind(a, b, equal_var=False)
    test_tablosu = pd.DataFrame([{"karşılaştırma": "SVD − SVD++ (RMSE)", "fark": a.mean() - b.mean(),
                                  "t": t, "p": p}]).round(6)
    test_tablosu.to_csv(TABLO / "06_model_testi.csv", index=False, encoding="utf-8-sig")

    # 4) Soğuk başlangıç kırılımı: test satırını kullanıcı/kitap eğitimde var mı diye 4 gruba ayır
    egitim, test = ortak.bolmeyi_oku()
    test = test.sort_values("puan_id").reset_index(drop=True)
    k_var = test["User-ID"].isin(set(egitim["User-ID"]))
    i_var = test["ISBN"].isin(set(egitim["ISBN"]))
    grup = np.select([k_var & i_var, k_var & ~i_var, ~k_var & i_var],
                     ["ikisi de biliniyor", "sadece kullanıcı", "sadece kitap"], "ikisi de yeni")
    # Her model için her tohumun tahmin dizisi. DİKKAT: tahminlerin ortalaması alınmaz (o bir topluluk
    # modeli olur ve tek modelden iyi çıkar); her tohumun grup RMSE'si ayrı hesaplanıp sonra ortalanır.
    tahminler = {"BaselineOnly": [np.load(KLASOR / "BaselineOnly_42.npy")],
                 "SVD": [np.load(KLASOR / f"SVD_{t}.npy") for t in tohum_analizi.TOHUMLAR],
                 "SVD++": [svdpp_tahmin[("Deney I", t)] for t in tohum_analizi.TOHUMLAR]}
    gercek = test["puan"].values
    satirlar = []
    for g in ["ikisi de biliniyor", "sadece kullanıcı", "sadece kitap", "ikisi de yeni"]:
        maske = grup == g
        satir = {"grup": g, "satır payı (%)": 100 * maske.mean()}
        for ad, diziler in tahminler.items():
            rmseler = [np.sqrt(np.mean((tah[maske] - gercek[maske]) ** 2)) for tah in diziler]
            satir[f"{ad} RMSE"] = np.mean(rmseler)
        satirlar.append(satir)
    soguk = pd.DataFrame(satirlar).round(4)
    soguk.to_csv(TABLO / "06_model_soguk_baslangic.csv", index=False, encoding="utf-8-sig")

    print(ozet.to_string(), test_tablosu.to_string(index=False), soguk.to_string(index=False), sep="\n\n")
    return ozet, test_tablosu, soguk


if __name__ == "__main__":
    calistir()
