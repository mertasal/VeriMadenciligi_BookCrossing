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
notebooks/         01_eda → 02_deney1_baseline → 03_preprocessing → 04_deney2 → 05_ek_deneyler
outputs/figures/   Tüm grafikler (PNG)
outputs/tables/    İstatistik ve sonuç tabloları (CSV)
src/ortak.py       İki deneyin ORTAK kodu: bölme, SVD++ parametreleri, metrikler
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
- [ ] 04_deney2
- [ ] 05_ek_deneyler
- [ ] Sunum
