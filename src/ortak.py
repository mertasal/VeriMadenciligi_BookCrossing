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


def svdpp_egit(egitim_df, kullanici="User-ID", kitap="ISBN", puan="puan"):
    """Eğitim tablosundan Surprise eğitim seti kurar ve SVD++ modelini eğitir.

    Döndürür: (model, eğitim süresi saniye)
    """
    reader = Reader(rating_scale=(1, 10))
    veri = Dataset.load_from_df(egitim_df[[kullanici, kitap, puan]], reader)
    trainset = veri.build_full_trainset()          # tüm eğitim verisi modele verilir
    model = SVDpp(**MODEL_PARAMETRELERI)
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


def tahmin_tablosu(tahminler):
    """Surprise tahmin listesini okunabilir bir DataFrame'e çevirir."""
    return pd.DataFrame([(p.uid, p.iid, p.r_ui, p.est) for p in tahminler],
                        columns=["User-ID", "ISBN", "gercek", "tahmin"])
