"""
Deney I ve Deney II'yi farklı tohumlarla (seed) tekrar eğitir: "sonuç rastgelelikten ne kadar etkileniyor?"

Her eğitim bittiği anda sonucu diske yazılır (önbellek). Çalışma yarıda kesilirse tekrar çağrıldığında
sadece eksik eğitimler yapılır. Parametreler ortak.MODEL_PARAMETRELERI ile aynıdır; sadece tohum değişir.

Komut satırından: python -m src.tohum_analizi
"""
import json
import os

# Her paralel süreç OpenBLAS'ı tek iş parçacığıyla kullansın. Aksi halde Windows'ta her süreç 16 çekirdek için
# ayrı bellek ayırmaya çalışıyor ve bellek yetmeyince süreç çöküyor. Sonuçları değiştirmez (SVD++ BLAS kullanmaz).
os.environ.setdefault("OPENBLAS_NUM_THREADS", "1")

import numpy as np
import pandas as pd

from src import ortak

KLASOR = ortak.ISLENMIS / "04_tohum"
TOHUMLAR = [42, 1, 2, 3, 4, 5, 6, 7, 8, 9]
DENEYLER = ["Deney I", "Deney II"]


def _dosya(deney, tohum):
    return KLASOR / f"{deney.replace(' ', '_')}_{tohum}"


def tek_egitim(deney, tohum):
    """Bir deneyi bir tohumla eğitir, test eder; metrikleri (.json) ve tahminleri (.npy) diske yazar."""
    if deney == "Deney I":
        egitim, test = ortak.bolmeyi_oku()
        arg = {}
    else:
        k = {"kullanici_id": str, "kitap_id": str}
        egitim = pd.read_csv(ortak.ISLENMIS / "egitim_islenmis.csv", dtype=k)
        test = pd.read_csv(ortak.ISLENMIS / "test_islenmis.csv", dtype=k)
        arg = dict(kullanici="kullanici_id", kitap="kitap_id", puan="puan")
    test = test.sort_values("puan_id")                     # iki deneyde aynı satır sırası
    model, sure = ortak.svdpp_egit(egitim, tohum=tohum, **arg)
    tahmin = ortak.tahmin_et(model, test, **arg)
    m = ortak.tum_metrikler(tahmin)
    m.update({"deney": deney, "tohum": tohum, "Eğitim süresi (sn)": sure})
    yol = _dosya(deney, tohum)
    np.save(yol.with_suffix(".npy"), np.array([p.est for p in tahmin]))
    yol.with_suffix(".json").write_text(json.dumps(m, ensure_ascii=False), encoding="utf-8")
    return m


def calistir(n_jobs=3):
    """Eksik eğitimleri paralel yapar. n_jobs küçük tutulur: her süreç veriyi ayrıca belleğe yükler."""
    from joblib import Parallel, delayed
    KLASOR.mkdir(parents=True, exist_ok=True)
    eksik = [(d, t) for t in TOHUMLAR for d in DENEYLER if not _dosya(d, t).with_suffix(".json").exists()]
    if eksik:
        print(f"{len(eksik)} eğitim yapılacak ({n_jobs} paralel süreç)", flush=True)
        for m in Parallel(n_jobs=n_jobs, return_as="generator_unordered")(delayed(tek_egitim)(d, t) for d, t in eksik):
            print(f"  {m['deney']} tohum {m['tohum']}: RMSE {m['RMSE']:.4f}", flush=True)
    return sonuclari_oku()


def sonuclari_oku():
    """Diskteki tüm tohum sonuçlarını (metrikler tablosu, tahminler sözlüğü) döndürür."""
    metrikler = pd.DataFrame([json.loads(_dosya(d, t).with_suffix(".json").read_text(encoding="utf-8"))
                              for t in TOHUMLAR for d in DENEYLER])
    tahminler = {(d, t): np.load(_dosya(d, t).with_suffix(".npy")) for t in TOHUMLAR for d in DENEYLER}
    return metrikler, tahminler


if __name__ == "__main__":
    calistir()
