# Veri Madenciliği Proje Ödevi — Book-Crossing + SVD++

BANÜ Bilgisayar Mühendisliği, Veri Madenciliği (2026–2027 Güz), Dr. Öğr. Üyesi Bahar Milani

- **Veri seti:** Book-Crossing (Book Recommendation Dataset) — https://www.kaggle.com/datasets/arashnic/book-recommendation-dataset
- **Problem:** Öneri sistemi
- **Algoritma:** SVD++ (`surprise.SVDpp`, n_factors=20, n_epochs=20, lr_all=0.007, reg_all=0.02)
- **Metrikler:** RMSE, MAE, Precision@K, Recall@K

## Klasör yapısı

```
data/raw/          Orijinal veri (Users.csv, Books.csv, Ratings.csv) — DOKUNULMAZ
data/processed/    Ön işlenmiş veri (03 not defteri üretir)
notebooks/         01_eda → 02_deney1_baseline → 03_preprocessing → 03b_benzerlik → 04_deney2 → 05_ek_deneyler
outputs/figures/   Tüm grafikler (PNG)
outputs/tables/    İstatistik ve sonuç tabloları (CSV)
src/ortak.py       İki deneyin ORTAK kodu: bölme, SVD++ parametreleri, metrikler
src/temizlik.py    Metin onarımı, ISBN onarımı, ülke standardizasyonu
src/tohum_analizi.py  Deney I ve II'yi 10 tohumla tekrar eğitir (sonuçları önbelleğe yazar)
src/ek_deney3.py   Baskıları birleştir / ayrı tut: doğrulama ve test eğitimleri (önbellekli)
src/model_karsilastirma.py  SVD++'ı düz SVD ve BaselineOnly ile karşılaştırır (doğrulama, Deney I, II, ayrı baskı)
```

## Kurulum ve çalıştırma (Windows)

```bash
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt

# Veriyi indir (Kaggle hesabı ve API token gerekir)
python -m kaggle datasets download -d arashnic/book-recommendation-dataset -p data/raw --unzip

# Not defterlerini sırayla çalıştır
jupyter lab notebooks/
```

Python 3.14 ile test edildi. Tüm rastgele işlemler `SEED = 42` ile sabitlenmiştir.

## Durum

- [x] 01_eda — veriyi tanıma, istatistik, temel görselleştirme, sorun envanteri
- [x] 02_deney1_baseline — ham veri + SVD++ (RMSE 1,657 · MAE 1,275); test bölmesi data/processed/bolme_test.csv
- [x] 03_preprocessing — temizleme, bütünleştirme, entity identification, dönüştürme, ayrıklaştırma, indirgeme, doğrulama ile seçimler
- [x] 03b_benzerlik — kosinüs, düzeltilmiş kosinüs, Jaccard, simple matching, Hamming, Minkowski ailesi, sıralı veri, Gower, sosyal ağ, k-NN aykırı değer
- [x] 04_deney2 — ön işlenmiş veri + SVD++ (RMSE 1,6585 · MAE 1,276); 10 tohum analizi, bootstrap, soğuk başlangıç, farkın kaynağı
- [x] 05_ek_deneyler — 0'lar puan olarak (RMSE 5,06); silme işlemlerinin etkisi; baskı birleştirme kararı doğrulama setinde (Ek Deney 3)
- [x] 06 model karşılaştırma (`python -m src.model_karsilastirma`) — doğrulamada ve testte düz SVD (1,6421) ve BaselineOnly (1,6492) SVD++'tan (1,6572) iyi; ön işlemenin etkisi SVD'de de aynı (baskı birleştirme az kötüleştiriyor, ayrı baskı = ham)
- [x] Sunum (Slides artifact: https://claude.ai/artifact/Qpm2qJULHEGcz5NZsxeWgt — kapak ve katkı slaytlarındaki isim/numaralar doldurulacak)

## Ana sonuç

| | Deney I (ham) | Deney II (ön işlenmiş) | Deney II' (Ek Deney 3: baskılar ayrı) |
|---|---|---|---|
| RMSE (tohum 42) | 1,6570 | 1,6585 | 1,6601 |
| RMSE (10 tohum ortalaması ± std) | 1,6572 ± 0,0012 | 1,6605 ± 0,0013 | 1,6577 ± 0,0017 |
| MAE (10 tohum ortalaması) | 1,2755 | 1,2772 | 1,2763 |
| F1@10 (10 tohum ortalaması) | 0,6976 | 0,6963 | 0,6983 |

Ön işleme veri kalitesini belirgin şekilde artırdı ama tahmin başarısını değiştirmedi. Deney II'deki küçük kötüleşme (RMSE binde 3)
aynı eserin baskılarının birleştirilmesinden geliyor; bu karar doğrulama setinde test edilince baskıları ayrı tutmak seçildi (Ek Deney 3)
ve bu ayarla ön işlenmiş veri RMSE'de ham veriyle aynı sonucu verdi (p = 0,49). Ayrıntılar `04_deney2` ve `05_ek_deneyler` sonuç bölümlerinde.

Tohum analizini yeniden üretmek için: `python -m src.tohum_analizi` (bellek: süreç başına ~2 GB).
