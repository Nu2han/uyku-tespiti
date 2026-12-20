RAHATSIZLIKLAR = {
    "Uyku apnesi": 20,
    "Uyku yapan ilaç kullanıyor": 20,
    "Uykusuzluk (insomnia)": 10,
    "Diyabet": 5,
    "Yüksek tansiyon": 5,
}

SURELER = {"1 saatten kısa": 0, "1-3 saat": 5, "3 saatten uzun": 15}
SURE_ARALIGI = {"1 saatten kısa": (0.5, 1), "1-3 saat": (1, 3), "3 saatten uzun": (3, 5)}

YOLLAR = {"Şehir içi": 0, "Şehirlerarası / otoyol": 10, "Dağ / köy yolu": 5}
YOL_NEDENLERI = {"Şehirlerarası / otoyol": "Tekdüze uzun yol (otoyol)",
                 "Dağ / köy yolu": "Virajlı, dikkat isteyen yol"}

HISLER = ["Çok yorgun", "Yorgun", "Normal", "İyi", "Çok dinç"]

AYARLAR = {
    "DÜŞÜK":  {"uyku_suresi": 1.5, "mola_dk": 120},
    "ORTA":   {"uyku_suresi": 1.2, "mola_dk": 60},
    "YÜKSEK": {"uyku_suresi": 1.0, "mola_dk": 30},
}


def saat_yazisi(saat):
    saat %= 24
    return f"{int(saat):02d}:{round(saat % 1 * 60):02d}"


def aralikta_mi(cikis, sure, bas, son):
    bitis = cikis + SURE_ARALIGI[sure][1]
    adim = cikis
    while adim <= bitis:
        if bas <= adim % 24 < son:
            return True
        adim += 0.25
    return False


def risk_hesapla(uyku_saati, sure, his, rahatsizliklar, cikis, yol):
    nedenler = []

    if uyku_saati < 4:
        nedenler.append((40, f"{uyku_saati:g} saat uyku (çok az)"))
    elif uyku_saati < 6:
        nedenler.append((25, f"{uyku_saati:g} saat uyku (az)"))
    elif uyku_saati < 7:
        nedenler.append((10, f"{uyku_saati:g} saat uyku (biraz az)"))

    if SURELER[sure]:
        nedenler.append((SURELER[sure], f"Yolculuk {sure.lower()}"))

    his_puani = (4 - HISLER.index(his)) * 5
    if his_puani:
        nedenler.append((his_puani, f"Kendini {his.lower()} hissediyor"))

    if aralikta_mi(cikis, sure, 0, 6):
        nedenler.append((15, "Yolculuk gece saatlerine denk geliyor (00:00-06:00)"))
    elif aralikta_mi(cikis, sure, 14, 16):
        nedenler.append((5, "Öğleden sonra uyku eğilimi (14:00-16:00)"))

    if YOLLAR[yol]:
        nedenler.append((YOLLAR[yol], YOL_NEDENLERI[yol]))

    for r in rahatsizliklar:
        if r in RAHATSIZLIKLAR:
            nedenler.append((RAHATSIZLIKLAR[r], r))

    puan = min(100, sum(p for p, _ in nedenler))
    seviye = "DÜŞÜK" if puan < 30 else "ORTA" if puan < 60 else "YÜKSEK"
    return {"puan": puan, "seviye": seviye, "nedenler": nedenler, **AYARLAR[seviye]}
