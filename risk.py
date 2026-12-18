# ============================================================
# YOL ONCESI RISK PUANI
# Uyku, yolculuk suresi, sürücünün hissi, saat ve rahatsizliklara bakip
# 0-100 arasi puan verir. Puan, kamera takibinin ne kadar hassas
# calisacagini belirler.
#
# Not: Puan agirliklari bu proje icin belirlenmis basit kurallardir,
# tibbi bir degerlendirme degildir.
# ============================================================

RAHATSIZLIKLAR = {                 # rahatsizlik: eklenen puan
    "Uyku apnesi": 20,
    "Uyku yapan ilaç kullanıyor": 20,
    "Uykusuzluk (insomnia)": 10,
    "Diyabet": 5,
    "Yüksek tansiyon": 5,
}

SURELER = {"1 saatten kısa": 0, "1-3 saat": 5, "3 saatten uzun": 15}

HISLER = ["Çok yorgun", "Yorgun", "Normal", "İyi", "Çok dinç"]

# Risk seviyesine gore takip ayarlari
AYARLAR = {
    "DÜŞÜK":  {"uyku_suresi": 1.5, "mola_dk": 120},
    "ORTA":   {"uyku_suresi": 1.2, "mola_dk": 60},
    "YÜKSEK": {"uyku_suresi": 1.0, "mola_dk": 30},
}


def risk_hesapla(uyku_saati, sure, his, rahatsizliklar, saat):
    """Puan, seviye, nedenler ve takip ayarlarini dondurur."""
    nedenler = []                  # (puan, aciklama)

    if uyku_saati < 4:
        nedenler.append((40, f"{uyku_saati:g} saat uyku (çok az)"))
    elif uyku_saati < 6:
        nedenler.append((25, f"{uyku_saati:g} saat uyku (az)"))
    elif uyku_saati < 7:
        nedenler.append((10, f"{uyku_saati:g} saat uyku (biraz az)"))

    if SURELER[sure]:
        nedenler.append((SURELER[sure], f"Yolculuk {sure.lower()}"))

    his_puani = (4 - HISLER.index(his)) * 5          # cok yorgun 20, cok dinc 0
    if his_puani:
        nedenler.append((his_puani, f"Kendini {his.lower()} hissediyor"))

    if 0 <= saat < 6:
        nedenler.append((15, "Gece yolculuğu (00:00-06:00)"))

    for r in rahatsizliklar:
        if r in RAHATSIZLIKLAR:
            nedenler.append((RAHATSIZLIKLAR[r], r))

    puan = min(100, sum(p for p, _ in nedenler))
    seviye = "DÜŞÜK" if puan < 30 else "ORTA" if puan < 60 else "YÜKSEK"
    return {"puan": puan, "seviye": seviye, "nedenler": nedenler, **AYARLAR[seviye]}
