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
- [x] 05_ek_deneyler — 0'lar puan olarak (RMSE 5,06); silme işlemlerinin etkisi
- [ ] Sunum

## Ana sonuç

| | Deney I (ham) | Deney II (ön işlenmiş) |
|---|---|---|
| RMSE (tohum 42) | 1,6570 | 1,6585 |
| RMSE (10 tohum ortalaması ± std) | 1,6572 ± 0,0012 | 1,6605 ± 0,0013 |
| MAE (tohum 42) | 1,2746 | 1,2762 |
| F1@10 (tohum 42) | 0,6982 | 0,6968 |

Ön işleme veri kalitesini belirgin şekilde artırdı ama tahmin başarısını değiştirmedi (RMSE binde 3 kötüleşti). Fark, aynı eserin
baskılarının birleştirilmesinden geliyor; ayrıntılar `04_deney2` not defterinin sonuç bölümünde.

Tohum analizini yeniden üretmek için: `python -m src.tohum_analizi` (bellek: süreç başına ~2 GB).
