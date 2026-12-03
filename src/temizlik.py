"""
Metin, ISBN ve ülke temizliği için küçük yardımcı fonksiyonlar.
Her fonksiyon tek bir değeri alır ve düzeltilmiş halini döndürür; DataFrame'e .map() ile uygulanır.
"""
import difflib
import html
import re

import ftfy
import pycountry


def metin_onar(s):
    """Bozuk karakterleri (mojibake) ve HTML kodlarını düzeltir.

    1) 'Ã?Â' kalıbı: metin iki kez yanlış kodlanmış ve arada bir bayt '?' olarak kaybolmuş.
       'Ã?Â¼' → 'Ã¼' yaparak tek katlı bozulmaya indiriyoruz.
    2) ftfy.fix_text: 'Ã¼' → 'ü' gibi tek katlı bozulmaları onarır.
    3) html.unescape: '&amp;' → '&', '&quot;' → '"'.
    """
    s = s.replace("Ã?Â", "Ã")
    s = ftfy.fix_text(s)
    return html.unescape(s).strip()


def anahtar(s):
    """Karşılaştırma anahtarı: küçük harf, noktalama yok, tek boşluk. 'Simon & Schuster, Inc.' → 'simon schuster inc'"""
    s = metin_onar(s).lower()
    s = re.sub(r"[^\w ]", " ", s)
    return re.sub(r"\s+", " ", s).strip()


YAYINEVI_EKLERI = r"\b(inc|incorporated|ltd|limited|llc|co|corp|corporation|company|publishing|publishers|publisher|pub|pubns|group)\b"


def yayinevi_anahtari(s):
    """Yayınevi adının şirket eklerinden arındırılmış hali. 'Bantam Books Inc.' ile 'Bantam Books' aynı olur."""
    s = re.sub(YAYINEVI_EKLERI, " ", anahtar(s))
    return re.sub(r"\s+", " ", s).strip()


# ---------------------------------------------------------------- ISBN
def isbn13_to_10(s13):
    """978 ile başlayan ISBN-13'ü ISBN-10'a çevirir (kontrol hanesi yeniden hesaplanır)."""
    govde = s13[3:12]
    toplam = sum((10 - i) * int(c) for i, c in enumerate(govde))
    k = (11 - toplam % 11) % 11
    return govde + ("X" if k == 10 else str(k))


def isbn10_gecerli_mi(s):
    """ISBN-10 kontrol hanesi doğrulaması: ağırlıklı toplam 11'e tam bölünmeli."""
    if not re.fullmatch(r"\d{9}[\dX]", s):
        return False
    return sum((10 - i) * (10 if c == "X" else int(c)) for i, c in enumerate(s)) % 11 == 0


def isbn_onar(s, katalog):
    """Hatalı ISBN'i düzeltmeye çalışır. Düzeltme SADECE sonuç Books kataloğunda varsa kabul edilir (kanıta dayalı).

    Döndürür: (yeni_isbn, uygulanan_kural)
    """
    temiz = re.sub(r"[^0-9X]", "", s.upper())            # küçük x → X, nokta/eğik çizgi/boşluk sil
    if s in katalog:
        return s, "değişmedi"
    if temiz in katalog:
        return temiz, "karakter temizliği"
    if len(temiz) == 9 and "0" + temiz in katalog:       # baştaki 0 kaybolmuş (Excel hatası)
        return "0" + temiz, "baştaki 0 eklendi"
    if len(temiz) == 13 and temiz.startswith("978") and isbn13_to_10(temiz) in katalog:
        return isbn13_to_10(temiz), "ISBN-13 → ISBN-10"
    return s.upper(), "düzeltilemedi"                    # katalogda yok; sadece büyük harfe çevrilir


# ---------------------------------------------------------------- Ülke
# Elle eşleme: yerel dildeki adlar, bölgeler, eski/kısa adlar, kodlama bozuklukları
ULKE_ESLEME = {
    "usa": "united states", "us": "united states", "u.s.a.": "united states", "u.s.a": "united states",
    "america": "united states", "united states of america": "united states",
    "uk": "united kingdom", "england": "united kingdom", "scotland": "united kingdom", "wales": "united kingdom",
    "northern ireland": "united kingdom", "u.k.": "united kingdom",
    "españa": "spain", "catalunya": "spain", "catalonia": "spain", "euskal herria": "spain",
    "galiza": "spain", "basque country": "spain",
    "deutschland": "germany", "nrw": "germany",
    "italia": "italy", "l`italia": "italy", "lombardia": "italy", "lazio": "italy", "sardegna": "italy",
    "la france": "france", "suisse": "switzerland", "belgique": "belgium", "la belgique": "belgium",
    "holland": "netherlands", "the netherlands": "netherlands", "brasil": "brazil", "la argentina": "argentina",
    "méxico": "mexico", "urugua": "uruguay", "u.a.e": "united arab emirates", "srilanka": "sri lanka",
    "burma": "myanmar", "macedonia": "north macedonia", "korea": "south korea", "cote d`ivoire": "côte d'ivoire",
    "turkey": "türkiye", "russia": "russian federation", "swaziland": "eswatini", "trinidad": "trinidad and tobago",
    "öð¹ú": "china", "中国": "china", "ä¸\xadå?½": "china", "中�": "china",
    # küçük harfe çevrilmiş bozuk karakterler (ftfy bunları onaramıyor çünkü 'Ã' → 'ã' olmuş)
    "espaã±a": "spain", "espaã?â±a": "spain", "mã?â©xico": "mexico",
    "brunei": "brunei darussalam", "cape verde": "cabo verde", "holy see": "holy see (vatican city state)",
    "macau": "macao", "u.s. virgin islands": "virgin islands, u.s.",
    "st. vincent and the grenadines": "saint vincent and the grenadines",
    "micronesia": "micronesia, federated states of", "alderney": "guernsey", "le canada": "canada",
    "london": "united kingdom", "monterrey": "mexico", "calabria": "italy", "phils": "philippines",
    "美国": "united states", "palestine": "palestine, state of", "republic of korea": "south korea",
    "canda": "canada", "people`s republic of china": "china",
}
# Yazım hatası düzeltmede aday listesi: kısa ve yaygın adlar. Resmi adlar ('Republic of Kenya') dahil edilmez,
# çünkü 'republic of korea' gibi değerleri yanlış ülkeye bağlarlar.
GECERLI_ADLAR = sorted({getattr(c, a).lower() for c in pycountry.countries
                        for a in ("name", "common_name") if hasattr(c, a)})

# 2004'te var olan ama bugünkü ISO listesinde olmayan ülkeler → olduğu gibi korunur
TARIHI_ULKELER = {"yugoslavia", "serbia and montenegro", "netherlands antilles", "kosovo"}


def ulke_standardize(s):
    """Ham ülke yazısını standart İngilizce ada çevirir; ülke değilse None döndürür."""
    s = metin_onar(s).lower().strip(" \"'.,;:!?-")        # baştaki/sondaki tırnak ve noktalama
    s = re.sub(r"\s*/\s*", " and ", s)                     # 'trinidad/tobago' → 'trinidad and tobago'
    if s in ("", "n/a", "na", "none"):
        return None
    s = ULKE_ESLEME.get(s, s)
    if s in TARIHI_ULKELER:
        return s
    try:
        ulke = pycountry.countries.lookup(s)                # ad, resmi ad, 2/3 harfli kod kabul edilir
    except LookupError:
        # Yazım hatası: en az 6 harfli ve geçerli bir ada %88+ benzeyen değer o ülke sayılır ('united statea')
        yakin = difflib.get_close_matches(s, GECERLI_ADLAR, n=1, cutoff=0.88) if len(s) >= 6 else []
        if not yakin:
            return None                                      # 'space', 'universe', 'c' gibi ülke olmayan değerler
        ulke = pycountry.countries.lookup(yakin[0])
    return getattr(ulke, "common_name", ulke.name).lower()  # 'Korea, Republic of' yerine 'South Korea' 
