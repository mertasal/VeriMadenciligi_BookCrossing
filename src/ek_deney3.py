"""
Ek Deney 3 — Aynı eserin baskılarını birleştirmeli mi? (karar DOĞRULAMA setinde verilir)

İki varyant, tek farkı kitap kimliği olacak şekilde kurulur:
  "birlestir"  : kitap = kitap_id        (aynı eserin baskıları tek kitap; Deney II'nin kendisi)
  "ayri_baski" : kitap = isbn_onarilmis  (her baskı ayrı kitap; ISBN onarımı ve diğer temizlikler korunur)

İki varyantta da aynı satırlar kullanılır: 03'teki eğitim satırları, test ile aynı (kullanıcı, eser) çifti olanlar
çıkarılmış halde (sızıntı silme). Aynı (kullanıcı, kitap) çifti birden fazla kez geçerse puanların ortalaması alınır.

Karar kuralı (sonuçlar görülmeden önce belirlendi): doğrulama setinde 3 tohumun ortalama RMSE'si düşük olan varyant seçilir.
Test seti seçimde kullanılmaz.

Her eğitimin sonucu bittiği anda diske yazılır; kesilirse kaldığı yerden devam eder.
Komut satırından: python -m src.ek_deney3 dogrulama   |   python -m src.ek_deney3 test
"""
import json
import os
import sys

# Her paralel süreç OpenBLAS'ı tek iş parçacığıyla kullansın (bkz. tohum_analizi.py)
os.environ.setdefault("OPENBLAS_NUM_THREADS", "1")

import numpy as np
import pandas as pd

from src import ortak

KLASOR = ortak.ISLENMIS / "05_ek3"
VARYANTLAR = {"birlestir": "kitap_id", "ayri_baski": "isbn_onarilmis"}
DOGRULAMA_TOHUMLARI = [42, 1, 2]
TEST_TOHUMLARI = [42, 1, 2, 3, 4, 5, 6, 7, 8, 9]          # Deney I / II tohum analiziyle aynı tohumlar


def satirlari_hazirla():
    """Eğitim satırları (sızıntı silinmiş, henüz birleştirilmemiş) ve test satırları."""
    k = {"kullanici_id": str, "kitap_id": str, "isbn_onarilmis": str}
    p = pd.read_csv(ortak.ISLENMIS / "puanlar_islenmis.csv", dtype=k,
                    usecols=["puan_id", "kullanici_id", "isbn_onarilmis", "kitap_id", "puan", "bolum"])
    egitim, test = p[p["bolum"] == "egitim"], p[p["bolum"] == "test"]
    test_ciftleri = set(zip(test["kullanici_id"], test["kitap_id"]))
    egitim = egitim[[c not in test_ciftleri for c in zip(egitim["kullanici_id"], egitim["kitap_id"])]]
    return egitim, test.sort_values("puan_id")


def dogrulama_kumeleri():
    """Eğitim satırlarını iç eğitim / doğrulama olarak böler (iki varyantta aynı satırlar).

    Doğrulamadaki bir (kullanıcı, eser) çiftinin başka baskısı iç eğitimde kalırsa "birlestir" varyantı için sızıntı olur.
    Adil olması için bu satırlar iki varyantın iç eğitiminden de çıkarılır.
    """
    egitim, _ = satirlari_hazirla()
    ic_egitim, dogrulama = ortak.dogrulama_bol(egitim)
    dogrulama_ciftleri = set(zip(dogrulama["kullanici_id"], dogrulama["kitap_id"]))
    ic_egitim = ic_egitim[[c not in dogrulama_ciftleri for c in zip(ic_egitim["kullanici_id"], ic_egitim["kitap_id"])]]
    return ic_egitim, dogrulama


def birlestir(df, kitap):
    """Aynı (kullanıcı, kitap) çiftinin puanlarının ortalamasını alır (03'teki tekrar birleştirme ile aynı)."""
    return df.groupby(["kullanici_id", kitap], as_index=False)["puan"].mean()


def _dosya(asama, varyant, tohum):
    return KLASOR / f"{asama}_{varyant}_{tohum}"


def tek_egitim(asama, varyant, tohum):
    kitap = VARYANTLAR[varyant]
    egitim, degerlendirme = dogrulama_kumeleri() if asama == "dogrulama" else satirlari_hazirla()
    egitim_tablosu = birlestir(egitim, kitap)
    arg = dict(kullanici="kullanici_id", kitap=kitap, puan="puan")
    model, sure = ortak.svdpp_egit(egitim_tablosu, tohum=tohum, **arg)
    tahmin = ortak.tahmin_et(model, degerlendirme, **arg)
    m = ortak.tum_metrikler(tahmin)
    bilinmeyen = (~degerlendirme[kitap].isin(set(egitim_tablosu[kitap]))).mean()
    m.update({"asama": asama, "varyant": varyant, "tohum": tohum, "Eğitim süresi (sn)": sure,
              "Eğitim satırı": len(egitim_tablosu), "Kitap sayısı": egitim_tablosu[kitap].nunique(),
              "Değerlendirme satırı": len(degerlendirme), "Bilinmeyen kitap oranı": bilinmeyen})
    yol = _dosya(asama, varyant, tohum)
    np.save(yol.with_suffix(".npy"), np.array([p.est for p in tahmin]))
    yol.with_suffix(".json").write_text(json.dumps(m, ensure_ascii=False), encoding="utf-8")
    return m


def isler(asama):
    if asama == "dogrulama":
        return [(asama, v, t) for t in DOGRULAMA_TOHUMLARI for v in VARYANTLAR]
    # Test: "birlestir" varyantı Deney II'nin eğitim verisini satır ve sıra dahil birebir üretir; sonuçları
    # tohum_analizi.py'deki Deney II sonuçlarıyla aynıdır. Bu yüzden testte sadece "ayri_baski" eğitilir.
    return [(asama, "ayri_baski", t) for t in TEST_TOHUMLARI]


def calistir(asama, n_jobs=2):
    """Eksik eğitimleri yapar ve o aşamanın tüm sonuçlarını tablo olarak döndürür."""
    from joblib import Parallel, delayed
    KLASOR.mkdir(parents=True, exist_ok=True)
    eksik = [i for i in isler(asama) if not _dosya(*i).with_suffix(".json").exists()]
    if eksik:
        print(f"{len(eksik)} eğitim yapılacak ({n_jobs} paralel süreç)", flush=True)
        for m in Parallel(n_jobs=n_jobs, return_as="generator_unordered")(delayed(tek_egitim)(*i) for i in eksik):
            print(f"  {m['asama']} {m['varyant']} tohum {m['tohum']}: RMSE {m['RMSE']:.4f}", flush=True)
    return pd.DataFrame([json.loads(_dosya(*i).with_suffix(".json").read_text(encoding="utf-8")) for i in isler(asama)])


if __name__ == "__main__":
    calistir(sys.argv[1])
