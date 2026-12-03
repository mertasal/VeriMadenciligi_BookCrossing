"""
Deney I ve Deney II'nin ORTAK kullandığı kodlar.

Ödev kuralı: iki deneyde aynı algoritma, aynı parametreler, aynı test seti ve aynı
metrikler kullanılmalı. Bu yüzden bunları tek bir dosyada tanımlıyoruz; iki not defteri
de buradan içe aktarır (import). Böylece biri yanlışlıkla değiştirilemez.
"""
import time
from collections import defaultdict
from pathlib import Path

import numpy as np
import pandas as pd
from sklearn.model_selection import train_test_split
from surprise import Dataset, Reader, SVDpp, accuracy

SEED = 42                     # tüm rastgele işlemler için sabit tohum
TEST_ORANI = 0.20             # açık puanların %20'si test, %80'i eğitim
ILGILI_ESIK = 7               # puan >= 7 ise kitap kullanıcı için "ilgili" (beğenilmiş) sayılır
K_DEGERLERI = [5, 10]         # Precision@K, Recall@K ... için K değerleri

# SVD++ parametreleri (Surprise varsayılanları). İki deneyde de AYNEN kullanılır.
MODEL_PARAMETRELERI = dict(n_factors=20, n_epochs=20, lr_all=0.007, reg_all=0.02, random_state=SEED)

PROJE = Path(__file__).resolve().parents[1]
HAM = PROJE / "data" / "raw"
ISLENMIS = PROJE / "data" / "processed"


def ham_puanlari_oku():
    """Ratings.csv'yi diskteki haliyle okur ve her satıra kalıcı bir kimlik (puan_id) verir.

    puan_id = satırın orijinal dosyadaki sırası. Deney II'de veri temizlense bile
    aynı test gözlemlerini bu kimlikle bulacağız.
    """
    r = pd.read_csv(HAM / "Ratings.csv", dtype=str, keep_default_na=False)
    r.insert(0, "puan_id", np.arange(len(r)))
    r["puan"] = r["Book-Rating"].astype(int)
    return r


def egitim_test_bol(acik_puanlar):
    """Açık puanları (1-10) sabit tohumla %80 eğitim / %20 test olarak böler.

    Bölme bir kez yapılır ve diske yazılır; Deney II aynı dosyaları okur.
    """
    egitim, test = train_test_split(acik_puanlar, test_size=TEST_ORANI, random_state=SEED)
    ISLENMIS.mkdir(parents=True, exist_ok=True)
    kolonlar = ["puan_id", "User-ID", "ISBN", "puan"]
    egitim[kolonlar].to_csv(ISLENMIS / "bolme_egitim.csv", index=False)
    test[kolonlar].to_csv(ISLENMIS / "bolme_test.csv", index=False)
    return egitim, test


def bolmeyi_oku():
    """Daha önce kaydedilmiş eğitim/test bölmesini okur (Deney II bunu kullanır)."""
    oku = lambda ad: pd.read_csv(ISLENMIS / ad, dtype={"User-ID": str, "ISBN": str})
    return oku("bolme_egitim.csv"), oku("bolme_test.csv")


def svdpp_egit(egitim_df, kullanici="User-ID", kitap="ISBN", puan="puan", olcek=(1, 10), tohum=None):
    """Eğitim tablosundan Surprise eğitim seti kurar ve SVD++ modelini eğitir.

    olcek: puanların alabileceği en küçük ve en büyük değer. Tahminler bu aralığa kırpılır.
    tohum: sadece "sonuç rastgelelikten ne kadar etkileniyor?" analizi için. Verilmezse SEED (42) kullanılır.
           Tohum bir model parametresi değildir; faktörlerin rastgele başlangıç değerlerini belirler.
    Döndürür: (model, eğitim süresi saniye)
    """
    reader = Reader(rating_scale=olcek)
    veri = Dataset.load_from_df(egitim_df[[kullanici, kitap, puan]], reader)
    trainset = veri.build_full_trainset()          # tüm eğitim verisi modele verilir
    parametreler = dict(MODEL_PARAMETRELERI)
    if tohum is not None:
        parametreler["random_state"] = tohum
    model = SVDpp(**parametreler)
    baslangic = time.time()
    model.fit(trainset)
    return model, time.time() - baslangic


def tahmin_et(model, test_df, kullanici="User-ID", kitap="ISBN", puan="puan"):
    """Test setindeki her (kullanıcı, kitap) için tahmin üretir. Surprise Prediction listesi döndürür."""
    testset = list(zip(test_df[kullanici], test_df[kitap], test_df[puan].astype(float)))
    return model.test(testset)


def siralama_metrikleri(tahminler, k, esik=ILGILI_ESIK):
    """Precision@K, Recall@K, F1@K, NDCG@K ve Hit Rate@K hesaplar.

    Yöntem (Surprise belgelerindeki yaklaşım):
      - Her kullanıcının test kitapları tahmin edilen puana göre büyükten küçüğe sıralanır.
      - İlk K kitap "önerilen liste" olur.
      - Gerçek puanı >= esik olan kitap "ilgili"dir.
      - Tahmini >= esik olan kitap "önerilmiş" sayılır.
    Precision@K = önerilen VE ilgili / önerilen        (önerilen yoksa 0)
    Recall@K    = önerilen VE ilgili / tüm ilgili      (ilgili yoksa 0)
    NDCG@K ve Hit Rate@K sadece en az bir ilgili kitabı olan kullanıcılar üzerinden ortalanır.
    """
    kullanici_tahminleri = defaultdict(list)
    for p in tahminler:
        kullanici_tahminleri[p.uid].append((p.est, p.r_ui))

    precision, recall, ndcg, hit = [], [], [], []
    for liste in kullanici_tahminleri.values():
        liste.sort(key=lambda x: x[0], reverse=True)          # tahmine göre sırala
        ilk_k = liste[:k]
        n_ilgili = sum(gercek >= esik for _, gercek in liste)
        n_onerilen = sum(tahmin >= esik for tahmin, _ in ilk_k)
        n_ikisi = sum((gercek >= esik) and (tahmin >= esik) for tahmin, gercek in ilk_k)

        precision.append(n_ikisi / n_onerilen if n_onerilen else 0)
        recall.append(n_ikisi / n_ilgili if n_ilgili else 0)

        if n_ilgili:                                          # sıralama kalitesi
            kazanc = [1 if gercek >= esik else 0 for _, gercek in ilk_k]
            dcg = sum(g / np.log2(i + 2) for i, g in enumerate(kazanc))
            idcg = sum(1 / np.log2(i + 2) for i in range(min(n_ilgili, k)))
            ndcg.append(dcg / idcg)
            hit.append(1 if any(kazanc) else 0)

    p, r = np.mean(precision), np.mean(recall)
    return {f"Precision@{k}": p, f"Recall@{k}": r,
            f"F1@{k}": 2 * p * r / (p + r) if (p + r) else 0,
            f"NDCG@{k}": np.mean(ndcg), f"HitRate@{k}": np.mean(hit)}


def tum_metrikler(tahminler):
    """RMSE, MAE ve tüm K değerleri için sıralama metriklerini tek sözlükte döndürür."""
    sonuc = {"RMSE": accuracy.rmse(tahminler, verbose=False),
             "MAE": accuracy.mae(tahminler, verbose=False)}
    for k in K_DEGERLERI:
        sonuc.update(siralama_metrikleri(tahminler, k))
    return sonuc


class PuanNormalizasyonu:
    """Kullanıcı bazlı puan normalizasyonu. İstatistikler SADECE eğitim setinden öğrenilir (veri sızıntısı yok).

    yontem:
      "yok"                 → puan aynen kullanılır
      "ortalama_merkezleme" → puan − kullanıcı ortalaması
      "zscore"              → (puan − kullanıcı ortalaması) / kullanıcı std'si
      "minmax"              → (puan − kullanıcı min) / (kullanıcı max − kullanıcı min)
      "ondalik"             → puan / 10^j  (decimal scaling; j, en büyük |puan| < 1 olacak şekilde seçilir)

    Eğitimde hiç olmayan (yeni) kullanıcılar için eğitim setinin genel istatistikleri kullanılır.
    """

    def __init__(self, yontem="yok"):
        self.yontem = yontem

    def ogren(self, egitim_df, kullanici="User-ID", puan="puan"):
        p = egitim_df[puan]
        self.genel = {"ort": p.mean(), "std": p.std(), "min": 1.0, "max": 10.0}
        g = egitim_df.groupby(kullanici)[puan]
        self.ist = pd.DataFrame({"ort": g.mean(), "std": g.std(), "min": g.min(), "max": g.max()})
        # Tek puanı olan veya hep aynı puanı veren kullanıcıda std = 0 / NaN olur → genel std kullan
        self.ist["std"] = self.ist["std"].where(self.ist["std"] > 0, self.genel["std"])
        # max == min ise aralık 0 olur → 1–10 ölçeğinin tamamını kullan
        esit = self.ist["max"] == self.ist["min"]
        self.ist.loc[esit, ["min", "max"]] = [1.0, 10.0]
        self.j = int(np.floor(np.log10(p.abs().max()))) + 1   # 10 → j = 2
        return self

    def _ist(self, kullanicilar):
        return self.ist.reindex(kullanicilar).fillna(self.genel).reset_index(drop=True)

    def donustur(self, kullanicilar, puanlar):
        s, r = self._ist(kullanicilar), np.asarray(puanlar, dtype=float)
        if self.yontem == "yok": return r
        if self.yontem == "ortalama_merkezleme": return r - s["ort"].values
        if self.yontem == "zscore": return (r - s["ort"].values) / s["std"].values
        if self.yontem == "minmax": return (r - s["min"].values) / (s["max"] - s["min"]).values
        if self.yontem == "ondalik": return r / 10 ** self.j
        raise ValueError(self.yontem)

    def geri_donustur(self, kullanicilar, degerler):
        s, x = self._ist(kullanicilar), np.asarray(degerler, dtype=float)
        if self.yontem == "yok": r = x
        elif self.yontem == "ortalama_merkezleme": r = x + s["ort"].values
        elif self.yontem == "zscore": r = x * s["std"].values + s["ort"].values
        elif self.yontem == "minmax": r = x * (s["max"] - s["min"]).values + s["min"].values
        elif self.yontem == "ondalik": r = x * 10 ** self.j
        return np.clip(r, 1, 10)                               # tahmin her zaman 1–10 aralığında


def normalize_egit_tahmin(egitim_df, test_df, yontem, kullanici="User-ID", kitap="ISBN", puan="puan"):
    """Normalizasyonu eğitimden öğren → dönüştürülmüş puanlarla SVD++ eğit → test tahminlerini geri dönüştür.

    Döndürür: (Surprise Prediction listesi, eğitim süresi)
    """
    from surprise.prediction_algorithms.predictions import Prediction
    norm = PuanNormalizasyonu(yontem).ogren(egitim_df, kullanici, puan)
    egitim_n = egitim_df[[kullanici, kitap]].copy()
    egitim_n["deger"] = norm.donustur(egitim_df[kullanici], egitim_df[puan])
    olcek = (egitim_n["deger"].min(), egitim_n["deger"].max())
    model, sure = svdpp_egit(egitim_n, kullanici, kitap, "deger", olcek=olcek)
    # clip=False: kırpmayı dönüştürülmüş ölçekte değil, geri dönüşümden sonra 1–10'da yapıyoruz
    ham = [model.predict(u, i, clip=False).est for u, i in zip(test_df[kullanici], test_df[kitap])]
    tahmin = norm.geri_donustur(test_df[kullanici], ham)
    return [Prediction(u, i, r, e, {}) for u, i, r, e in
            zip(test_df[kullanici], test_df[kitap], test_df[puan].astype(float), tahmin)], sure


def dogrulama_bol(egitim_df, oran=0.10):
    """Eğitim setinin içinden bir doğrulama (validation) seti ayırır.

    Eşik ve yöntem seçimleri BU set üzerinde yapılır; test seti seçim için hiç kullanılmaz.
    """
    return train_test_split(egitim_df, test_size=oran, random_state=SEED)


def tahmin_tablosu(tahminler):
    """Surprise tahmin listesini okunabilir bir DataFrame'e çevirir."""
    return pd.DataFrame([(p.uid, p.iid, p.r_ui, p.est) for p in tahminler],
                        columns=["User-ID", "ISBN", "gercek", "tahmin"])
