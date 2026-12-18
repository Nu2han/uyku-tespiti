# ============================================================
# UYKU VE YORGUNLUK TESPITI  (Python + OpenCV + MediaPipe)
#
# Calistirma:
#   python uyku_tespiti_pro.py              -> kamera
#   python uyku_tespiti_pro.py video.mp4    -> video dosyasi
#
# Tuslar:
#   q = cikis (rapor kaydedilir)      k = kisiye ozel kalibrasyon
#   i = goruntu iyilestirme ac/kapat  s = ekran goruntusu kaydet
#   t = uyanma testi ac/kapat
#
# Akis:  kamera -> goruntu iyilestirme -> yuz noktalari -> olcum
#        -> karar -> yorgunluk puani -> uyanma testi -> ekran + alarm + kayit
#
# Ayni klasorde olmali: alarm.py, uyanma_testi.py
# ============================================================

import csv
import os
import sys
import time
from collections import deque

import cv2
import mediapipe as mp
import numpy as np

from alarm import SEVIYE_SAYISI, Alarm, kisa_bip, seviye_db
from uyanma_testi import YAVAS_TEPKI, UyanmaTesti

# ---------------- AYARLAR ----------------
# Goz
VARSAYILAN_ESIK = 0.18     # EAR bunun altindaysa goz kapali (kalibrasyonsuz)
OLCUM_SURESI = 3.0         # kalibrasyon: 3 sn acik goz, 3 sn kapali goz olculur
GECIS_SURESI = 2.0         # arada gozu kapatmak icin taninan sure
EN_AZ_FARK = 0.04          # acik ve kapali deger bundan yakinsa kalibrasyon gecersiz
YUMUSATMA = 3              # son 3 karenin ortancasi alinir (titremeyi onler)
UYKU_SURESI = 1.5          # goz bu kadar saniye kapali kalirsa uyku alarmi
# Agiz
ESNEME_ESIGI = 0.60        # agiz acikligi orani bunun ustundeyse agiz acik
ESNEME_SURESI = 1.0        # agiz bu kadar saniye acik kalirsa esneme
# Bas
BAS_ACISI = 22             # bas normal durusundan bu kadar derece saparsa dusmus sayilir
BAS_SURESI = 2.0           # bas bu kadar saniye egik kalirsa alarm
BAS_OLCUM_SAYISI = 45      # normal durus ilk 45 kareden ogrenilir
# Yuz kaybolursa
KAYIP_SINIRI = 10.0        # yuz bu kadar saniye gorunmezse kisi gitmis sayilir
# Yorgunluk puani
PENCERE = 60.0             # son 60 saniyeye bakilir
PERCLOS_SINIRI = 15.0      # gozun kapali kaldigi zaman yuzdesi: 15 ve ustu tam puan
# Goruntu
KARANLIK_SINIRI = 90       # ortalama parlaklik (0-255) bunun altindaysa ortam karanlik

# MediaPipe yuzde 468 nokta bulur. Bize sadece birkac tanesi lazim.
# Sira: p1 (kose), p2, p3 (ust kapak), p4 (kose), p5, p6 (alt kapak)
GOZ_1 = [33, 160, 158, 133, 153, 144]
GOZ_2 = [362, 385, 387, 263, 373, 380]
AGIZ = [78, 13, 308, 14]   # sol kose, ust dudak, sag kose, alt dudak
ALIN, CENE = 10, 152

YESIL, SARI, KIRMIZI = (0, 200, 0), (0, 200, 255), (0, 0, 255)
BEYAZ, GRI, KOYU = (255, 255, 255), (150, 150, 150), (35, 30, 30)
YUKSEKLIK, PANEL_GEN = 480, 340     # kamera yuksekligi, sag panel genisligi

KLASOR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "kayitlar")


# ---------------- 1) GORUNTU ISLEME ----------------
def goruntuyu_iyilestir(kare):
    """Sadece parlaklik (L) kanalinda calisir, renkler bozulmaz.
    Ortam karanliksa once gama ile aydinlatir, sonra CLAHE ile kontrasti artirir."""
    l, a, b = cv2.split(cv2.cvtColor(kare, cv2.COLOR_BGR2LAB))
    karanlik = l.mean() < KARANLIK_SINIRI
    if karanlik:
        tablo = np.array([255 * (i / 255) ** 0.6 for i in range(256)], np.uint8)
        l = cv2.LUT(l, tablo)
        l = cv2.medianBlur(l, 3)     # karanlikta artan kamera gurultusunu azaltir
    l = cv2.createCLAHE(clipLimit=2.0, tileGridSize=(8, 8)).apply(l)
    return cv2.cvtColor(cv2.merge((l, a, b)), cv2.COLOR_LAB2BGR), karanlik


def goz_paneli(kare, goz):
    """Gozu kesip gri -> esikleme -> morfoloji adimlarini yan yana gosterir.
    Sadece gosterim icindir, uyku kararini etkilemez."""
    x, y, w, h = cv2.boundingRect(goz.astype(np.int32))
    pay = w // 3
    kesit = kare[max(0, y - pay):y + h + pay, max(0, x - pay):x + w + pay]
    if kesit.size == 0:
        return None
    gri = cv2.cvtColor(cv2.resize(kesit, (104, 65)), cv2.COLOR_BGR2GRAY)
    yumusak = cv2.GaussianBlur(gri, (5, 5), 0)
    _, ikili = cv2.threshold(yumusak, 0, 255, cv2.THRESH_BINARY_INV + cv2.THRESH_OTSU)
    cekirdek = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (5, 5))
    temiz = cv2.morphologyEx(ikili, cv2.MORPH_OPEN, cekirdek)    # ufak gurultuyu sil
    temiz = cv2.morphologyEx(temiz, cv2.MORPH_CLOSE, cekirdek)   # delikleri kapat
    return cv2.cvtColor(np.hstack((gri, ikili, temiz)), cv2.COLOR_GRAY2BGR)


# ---------------- 2) OLCUM ----------------
def mesafe(a, b):
    return float(np.linalg.norm(a - b))


def goz_orani(p):
    """EAR = (dikey1 + dikey2) / (2 * yatay). Goz kapaninca kuculur."""
    return (mesafe(p[1], p[5]) + mesafe(p[2], p[4])) / (2 * mesafe(p[0], p[3]) + 1e-6)


def agiz_orani(p):
    """Agiz yuksekligi / agiz genisligi. Esnerken buyur."""
    return mesafe(p[1], p[3]) / (mesafe(p[0], p[2]) + 1e-6)


def bas_acilari(nokta3d):
    """Basin iki acisini derece olarak verir.
    one: alin-cene cizgisinin one/arkaya egimi (derinlik z'den bulunur)
    yan: iki gozun dis kosesini birlestiren cizginin egimi"""
    _, dy, dz = nokta3d[CENE] - nokta3d[ALIN]
    one = np.degrees(np.arctan2(dz, dy))
    dx, dy, _ = nokta3d[263] - nokta3d[33]
    yan = np.degrees(np.arctan2(dy, dx))
    return np.array([one, yan])


# ---------------- 3) KARAR ----------------
class UykuTakip:
    """Her karede olcumleri alir, kisinin durumunu soyler."""

    def __init__(self):
        self.sifirla()

    def sifirla(self):
        # kalibrasyon
        self.baslangic = None
        self.acik_olcum, self.kapali_olcum = [], []
        self.esik = VARSAYILAN_ESIK     # None = kalibrasyon suruyor
        # goz
        self.son_earlar = deque(maxlen=YUMUSATMA)
        self.kapanma_ani = None         # gozun kapandigi an (aciksa None)
        self.kapali_sure = 0.0
        # agiz
        self.agiz_ani = None
        self.esneme_sayildi = False
        # bas
        self.bas_olcum = []
        self.bas_normal = None          # kisinin normal durusu (one, yan)
        self.bas_sapma = 0.0            # iki yondeki en buyuk sapma
        self.yan_sapma = 0.0            # sadece yana egilme
        self.egilme_ani = None          # basin egildigi an (dikse None)
        # genel
        self.son_yuz_ani = None
        self.sayac = {"KIRPMA": 0, "ESNEME": 0, "UYKU": 0, "BAS DUSMESI": 0}
        self.yeni_olaylar = []          # bu karede olan olaylar
        self.onceki_durum = None

    def kalibrasyon_baslat(self):
        self.sifirla()
        self.esik = None

    def olay(self, ad):
        self.sayac[ad] += 1
        self.yeni_olaylar.append(ad)

    def kalibrasyon(self, ear, simdi):
        """Once acik, sonra kapali gozu olcer. Esik ikisinin tam ortasidir."""
        if self.baslangic is None:
            self.baslangic = simdi
        gecen = simdi - self.baslangic

        if gecen < OLCUM_SURESI:
            self.acik_olcum.append(ear)
            return "GOZLERI ACIK TUT"
        if gecen < OLCUM_SURESI + GECIS_SURESI:
            return "SIMDI GOZLERI KAPAT"
        if gecen < 2 * OLCUM_SURESI + GECIS_SURESI:
            self.kapali_olcum.append(ear)
            return "KAPALI TUT"

        self.esik = VARSAYILAN_ESIK
        if self.acik_olcum and self.kapali_olcum:
            acik = float(np.median(self.acik_olcum))
            kapali = float(np.median(self.kapali_olcum))
            print(f"Acik goz: {acik:.3f}   Kapali goz: {kapali:.3f}")
            if acik - kapali >= EN_AZ_FARK:
                self.esik = (acik + kapali) / 2
                return "KALIBRASYON BITTI"
        print("Kalibrasyon olmadi, varsayilan esik kullaniliyor.")
        return "KALIBRASYON BITTI"

    def goz_kontrol(self, ear, simdi):
        if ear < self.esik:
            if self.kapanma_ani is None:
                self.kapanma_ani = simdi
            self.kapali_sure = simdi - self.kapanma_ani
            return
        # Goz acik. Az once kisa sureli kapandiysa bu bir kirpmadir.
        if self.kapanma_ani is not None and self.kapali_sure < UYKU_SURESI:
            self.olay("KIRPMA")
        self.kapanma_ani = None
        self.kapali_sure = 0.0

    def esneme_kontrol(self, agiz, simdi):
        if agiz <= ESNEME_ESIGI:
            self.agiz_ani = None
            self.esneme_sayildi = False
            return
        if self.agiz_ani is None:
            self.agiz_ani = simdi
        if simdi - self.agiz_ani >= ESNEME_SURESI and not self.esneme_sayildi:
            self.olay("ESNEME")
            self.esneme_sayildi = True

    def bas_kontrol(self, bas, simdi):
        # Once normal durusu ogren (gozler acikken)
        if self.bas_normal is None:
            if self.kapanma_ani is None:
                self.bas_olcum.append(bas)
            if len(self.bas_olcum) >= BAS_OLCUM_SAYISI:
                self.bas_normal = np.median(self.bas_olcum, axis=0)
            return
        # Sonra normal durustan ne kadar saptigina bak
        sapma = np.abs(bas - self.bas_normal)
        self.bas_sapma, self.yan_sapma = float(sapma.max()), float(sapma[1])
        if self.bas_sapma < BAS_ACISI:
            self.egilme_ani = None
        elif self.egilme_ani is None:
            self.egilme_ani = simdi

    def guncelle(self, ear, agiz, bas, simdi):
        self.yeni_olaylar = []
        if ear is None:
            durum = self.yuz_yok(simdi)
        else:
            self.son_yuz_ani = simdi
            self.son_earlar.append(ear)
            ear = float(np.median(self.son_earlar))
            if self.esik is None:
                return self.kalibrasyon(ear, simdi)
            self.goz_kontrol(ear, simdi)
            self.esneme_kontrol(agiz, simdi)
            self.bas_kontrol(bas, simdi)
            durum = self.durum_sec(simdi)

        # Yeni basladiysa olay olarak say
        if durum != self.onceki_durum:
            if durum == "UYUYOR":
                self.olay("UYKU")
            elif durum == "BAS DUSTU":
                self.olay("BAS DUSMESI")
        self.onceki_durum = durum
        return durum

    def yuz_yok(self, simdi):
        """Goz kapaliyken ya da bas egikken yuz kaybolduysa bas one dusmus
        olabilir: sure saymaya devam eder. Yoksa kisi cekilmistir."""
        if self.esik is None:
            return "YUZ YOK"
        kayip = simdi - self.son_yuz_ani if self.son_yuz_ani is not None else KAYIP_SINIRI
        supheli = self.kapanma_ani is not None or self.egilme_ani is not None
        if not supheli or kayip >= KAYIP_SINIRI:
            self.kapanma_ani = self.egilme_ani = None
            self.kapali_sure = 0.0
            return "YUZ YOK"
        if self.kapanma_ani is not None:
            self.kapali_sure = simdi - self.kapanma_ani
        return self.durum_sec(simdi)

    def durum_sec(self, simdi):
        """Birden fazla belirti varsa en onemlisi yazilir."""
        if self.kapali_sure >= UYKU_SURESI:
            return "UYUYOR"
        if self.egilme_ani is not None and simdi - self.egilme_ani >= BAS_SURESI:
            return "BAS DUSTU"
        if self.kapanma_ani is not None:
            return "GOZ KAPALI"
        return "ESNIYOR" if self.esneme_sayildi else "UYANIK"


# ---------------- 4) YORGUNLUK PUANI ----------------
class Yorgunluk:
    """Son 60 saniyeye bakip 0-100 arasi puan verir.
    PERCLOS = gozun kapali kaldigi surenin pencereye orani (yuzde)."""

    PUAN = {"ESNEME": 15, "UYKU": 25, "BAS DUSMESI": 25, "YAVAS TEPKI": 15}

    def __init__(self):
        self.kapali_anlar = deque()    # (zaman, o karede gecen sure)
        self.olaylar = deque()         # (zaman, puan)
        self.onceki = None
        self.perclos = self.puan = 0.0

    def guncelle(self, goz_kapali, yeni_olaylar, simdi):
        gecen = min(simdi - self.onceki, 0.5) if self.onceki is not None else 0.0
        self.onceki = simdi
        if goz_kapali:
            self.kapali_anlar.append((simdi, gecen))
        for ad in yeni_olaylar:
            if ad in self.PUAN:
                self.olaylar.append((simdi, self.PUAN[ad]))
        # 60 saniyeden eski olanlari at
        for liste in (self.kapali_anlar, self.olaylar):
            while liste and simdi - liste[0][0] > PENCERE:
                liste.popleft()

        self.perclos = 100 * sum(sure for _, sure in self.kapali_anlar) / PENCERE
        goz_puani = 50 * min(self.perclos / PERCLOS_SINIRI, 1)
        self.puan = min(100, goz_puani + sum(p for _, p in self.olaylar))

    def seviye(self):
        if self.puan < 30:
            return "DINC", YESIL
        if self.puan < 60:
            return "YORGUN", SARI
        return "COK YORGUN", KIRMIZI


# ---------------- 5) EKRAN ----------------
def yaz(kare, metin, yer, renk=BEYAZ, boy=0.5):
    cv2.putText(kare, metin, yer, cv2.FONT_HERSHEY_SIMPLEX, boy, (0, 0, 0), 4, cv2.LINE_AA)
    cv2.putText(kare, metin, yer, cv2.FONT_HERSHEY_SIMPLEX, boy, renk, 1, cv2.LINE_AA)


def grafik_ciz(resim, degerler, esik, x, y, gen, yuk):
    """EAR degerlerini cizgi grafik yapar. Kirmizi cizgi = kapali goz esigi.
    Degerde None varsa (yuz yok) cizgi orada kesilir."""
    ust = 0.45                                 # grafikteki en buyuk EAR
    cv2.rectangle(resim, (x, y), (x + gen, y + yuk), GRI, 1)

    def satir(deger):
        return int(y + yuk - min(deger, ust) / ust * yuk)

    onceki = None
    for i, deger in enumerate(degerler):
        if deger is None:
            onceki = None
            continue
        nokta = (int(x + i * gen / max(len(degerler) - 1, 1)), satir(deger))
        if onceki is not None:
            cv2.line(resim, onceki, nokta, YESIL, 1, cv2.LINE_AA)
        onceki = nokta
    if esik is not None:
        cv2.line(resim, (x, satir(esik)), (x + gen, satir(esik)), KIRMIZI, 1)


def kamerayi_ciz(kare, durum, gruplar, test, alarm_seviye):
    yuk, gen = kare.shape[:2]
    renk = {"UYANIK": YESIL, "UYUYOR": KIRMIZI, "BAS DUSTU": KIRMIZI}.get(durum, SARI)
    for grup in gruplar:
        cv2.polylines(kare, [grup.astype(np.int32)], True, renk, 1, cv2.LINE_AA)
    yaz(kare, durum, (15, 35), renk, 0.9)
    if durum in ("UYUYOR", "BAS DUSTU"):
        cv2.rectangle(kare, (0, 0), (gen - 1, yuk - 1), KIRMIZI, 12)
        yaz(kare, "UYAN!", (gen // 2 - 90, yuk - 50), KIRMIZI, 2.0)
    elif test.mesaj():
        cv2.rectangle(kare, (0, 0), (gen - 1, yuk - 1), SARI, 12)
        yaz(kare, "Uyandigini kanitla:", (30, yuk - 80), BEYAZ, 0.7)
        yaz(kare, test.mesaj(), (30, yuk - 40), SARI, 1.1)
    if alarm_seviye is not None:
        yaz(kare, f"Alarm {alarm_seviye + 1}/{SEVIYE_SAYISI}  ({seviye_db(alarm_seviye):.0f} dB)",
            (gen - 235, 35), KIRMIZI, 0.6)


def paneli_ciz(takip, yorgunluk, test, test_acik, ear, son_earlar, goz_resmi, iyilestirme, karanlik, fps):
    p = np.full((YUKSEKLIK, PANEL_GEN, 3), KOYU, np.uint8)

    # Yorgunluk cubugu
    seviye, renk = yorgunluk.seviye()
    yaz(p, f"Yorgunluk: {yorgunluk.puan:.0f}/100  {seviye}", (14, 26), renk, 0.55)
    cv2.rectangle(p, (14, 36), (326, 52), GRI, 1)
    cv2.rectangle(p, (15, 37), (15 + int(310 * yorgunluk.puan / 100), 51), renk, -1)

    # Sayilar
    esik = "-" if takip.esik is None else f"{takip.esik:.2f}"
    bas = "ogreniliyor" if takip.bas_normal is None else f"{takip.bas_sapma:.0f} derece"
    isik = "kapali" if not iyilestirme else "acik (karanlik)" if karanlik else "acik"
    tepki = f"{test.tepkiler[-1]:.1f} sn" if test.tepkiler else "-"
    satirlar = [
        f"EAR: {'-' if ear is None else f'{ear:.2f}'}   Esik: {esik}",
        f"PERCLOS (60 sn): %{yorgunluk.perclos:.1f}",
        f"Kapali sure: {takip.kapali_sure:.1f} sn",
        f"Bas sapmasi: {bas}",
        f"Kirpma: {takip.sayac['KIRPMA']}   Esneme: {takip.sayac['ESNEME']}",
        f"Uyku: {takip.sayac['UYKU']}   Bas dusmesi: {takip.sayac['BAS DUSMESI']}",
        f"Iyilestirme: {isik}   FPS: {fps:.0f}",
        f"Uyanma testi: {'acik' if test_acik else 'kapali'}   Son tepki: {tepki}",
    ]
    for i, metin in enumerate(satirlar):
        yaz(p, metin, (14, 74 + i * 20))

    # Canli grafik
    yaz(p, "Goz acikligi (kirmizi = esik)", (14, 240), GRI, 0.45)
    grafik_ciz(p, son_earlar, takip.esik, 14, 248, 312, 90)

    # Goz uzerindeki goruntu isleme adimlari
    yaz(p, "gri | esikleme | morfoloji", (14, 360), GRI, 0.45)
    if goz_resmi is not None:
        h, w = goz_resmi.shape[:2]
        p[368:368 + h, 14:14 + w] = goz_resmi

    yaz(p, "q cikis  k kalibrasyon  i isik  t test  s foto", (14, 465), GRI, 0.4)
    return p


# ---------------- 6) KAYIT VE RAPOR ----------------
def resim_kaydet(ad, resim):
    """imwrite Turkce karakterli klasorlerde calismaz, bu yol calisir."""
    os.makedirs(KLASOR, exist_ok=True)
    yol = os.path.join(KLASOR, ad)
    cv2.imencode(".png", resim)[1].tofile(yol)
    print("Kaydedildi:", yol)


def rapor_kaydet(gecmis, olaylar, sure, esik, en_yuksek, tepkiler):
    """Cikista olaylari Excel'de acilan CSV'ye, oturum ozetini resme yazar."""
    if not gecmis:
        return
    damga = time.strftime("%Y%m%d_%H%M%S")
    os.makedirs(KLASOR, exist_ok=True)
    with open(os.path.join(KLASOR, f"olaylar_{damga}.csv"), "w",
              newline="", encoding="utf-8-sig") as f:
        yazici = csv.writer(f, delimiter=";")
        yazici.writerow(["saniye", "olay"])
        yazici.writerows([f"{t:.1f}".replace(".", ","), ad] for t, ad in olaylar)

    r = np.full((430, 900, 3), KOYU, np.uint8)
    yaz(r, "Oturum Raporu", (30, 40), BEYAZ, 0.9)
    sayi = {ad: sum(1 for _, o in olaylar if o == ad)
            for ad in ("KIRPMA", "ESNEME", "UYKU", "BAS DUSMESI")}
    tepki = f"{np.mean(tepkiler):.1f} sn" if tepkiler else "-"
    yaz(r, f"Sure: {sure:.0f} sn    En yuksek yorgunluk: {en_yuksek:.0f}/100"
           f"    Ortalama tepki: {tepki}", (30, 75))
    yaz(r, "    ".join(f"{ad}: {n}" for ad, n in sayi.items()), (30, 100))
    yaz(r, "Goz acikligi (EAR), kirmizi cizgi = esik", (30, 135), GRI)
    grafik_ciz(r, gecmis, esik, 30, 145, 840, 200)
    renkler = {"ESNEME": SARI, "UYKU": KIRMIZI, "BAS DUSMESI": (255, 120, 0)}
    for t, ad in olaylar:
        if ad in renkler:
            x = int(30 + 840 * min(t / max(sure, 0.1), 1))
            cv2.line(r, (x, 145), (x, 360), renkler[ad], 2)
    for i, (ad, renk) in enumerate(renkler.items()):
        cv2.rectangle(r, (30 + i * 170, 385), (44 + i * 170, 399), renk, -1)
        yaz(r, ad, (52 + i * 170, 398))
    resim_kaydet(f"rapor_{damga}.png", r)


# ---------------- 7) ANA PROGRAM ----------------
def main():
    if not hasattr(mp, "solutions"):
        print("Bu MediaPipe surumu uygun degil. Python 3.9-3.12 ile sunu calistir:")
        print("  pip install mediapipe==0.10.21")
        return
    dosya = sys.argv[1] if len(sys.argv) > 1 else None
    kaynak = cv2.VideoCapture(dosya if dosya else 0)
    if not kaynak.isOpened():
        print("Kamera ya da video acilamadi. Kamerayi kullanan baska program var mi?")
        return
    video_fps = kaynak.get(cv2.CAP_PROP_FPS) or 30

    yuz_bulucu = mp.solutions.face_mesh.FaceMesh(
        max_num_faces=1, refine_landmarks=True,
        min_detection_confidence=0.5, min_tracking_confidence=0.5)

    takip, yorgunluk = UykuTakip(), Yorgunluk()
    alarm, test, test_acik = Alarm(), UyanmaTesti(), True
    son_earlar = deque(maxlen=150)     # canli grafik icin
    gecmis, olaylar = [], []           # rapor icin
    iyilestirme, karanlik = True, False
    onceki_durum = onceki_seviye = None
    ilk = onceki_an = None
    en_yuksek, fps, kare_no, simdi = 0.0, 0.0, 0, 0.0

    while True:
        var, kare = kaynak.read()
        if not var:
            break
        kare_no += 1
        simdi = kare_no / video_fps if dosya else time.time()
        if ilk is None:
            ilk = simdi
        if onceki_an is not None:
            fps = 0.9 * fps + 0.1 / max(simdi - onceki_an, 0.001)
        onceki_an = simdi

        # 1. Goruntuyu hazirla
        if not dosya:
            kare = cv2.flip(kare, 1)   # ayna goruntusu
        oran = YUKSEKLIK / kare.shape[0]
        kare = cv2.resize(kare, (int(kare.shape[1] * oran), YUKSEKLIK))
        if iyilestirme:
            kare, karanlik = goruntuyu_iyilestir(kare)
        yuk, gen = kare.shape[:2]

        # 2. Yuz noktalarini bul ve olc
        sonuc = yuz_bulucu.process(cv2.cvtColor(kare, cv2.COLOR_BGR2RGB))
        ear, agiz, bas, gruplar, goz_resmi = None, 0.0, None, [], None
        if sonuc.multi_face_landmarks:
            noktalar = sonuc.multi_face_landmarks[0].landmark
            # MediaPipe 0-1 arasi deger verir, piksele ceviriyoruz (z = derinlik)
            nokta3d = np.array([(n.x * gen, n.y * yuk, n.z * gen) for n in noktalar])
            piksel = nokta3d[:, :2]
            goz1, goz2, agiz_n = piksel[GOZ_1], piksel[GOZ_2], piksel[AGIZ]
            ear = (goz_orani(goz1) + goz_orani(goz2)) / 2
            agiz = agiz_orani(agiz_n)
            bas = bas_acilari(nokta3d)
            gruplar = [goz1, goz2, agiz_n]
            goz_resmi = goz_paneli(kare, goz1)

        # 3. Karar ver
        durum = takip.guncelle(ear, agiz, bas, simdi)
        yeni_olaylar = list(takip.yeni_olaylar)
        kalibrasyonda = takip.esik is None

        # 4. Uyanma testi: gorev bitmeden alarm susmaz
        tepki = test.guncelle(durum, yeni_olaylar, agiz, takip.yan_sapma, simdi)
        if not test_acik and durum not in ("UYUYOR", "BAS DUSTU"):
            test.iptal()
        if tepki is not None:
            olaylar.append((simdi - ilk, f"UYANMA TESTI {tepki:.1f} sn".replace(".", ",")))
            if tepki > YAVAS_TEPKI:
                yeni_olaylar.append("YAVAS TEPKI")

        # 5. Yorgunluk puani ve kayit
        goz_kapali = takip.kapanma_ani is not None and not kalibrasyonda
        yorgunluk.guncelle(goz_kapali, yeni_olaylar, simdi)
        en_yuksek = max(en_yuksek, yorgunluk.puan)
        son_earlar.append(ear)
        gecmis.append(ear)
        olaylar += [(simdi - ilk, ad) for ad in yeni_olaylar]

        # 6. Sesli uyari
        seviye = yorgunluk.seviye()[0]
        alarm_seviye = test.alarm_seviyesi(simdi)
        alarm.ayarla(alarm_seviye)
        if alarm_seviye is None and seviye == "COK YORGUN" and onceki_seviye != seviye:
            kisa_bip()
        if durum != onceki_durum and durum in ("SIMDI GOZLERI KAPAT", "KALIBRASYON BITTI"):
            kisa_bip()
        onceki_durum, onceki_seviye = durum, seviye

        # 7. Ekrani ciz
        kamerayi_ciz(kare, durum, gruplar, test, alarm_seviye)
        if kalibrasyonda:
            yaz(kare, "1. bipte gozunu kapat, 2. bipte ac", (15, 65))
        elif seviye == "COK YORGUN":
            yaz(kare, "MOLA VER", (15, 65), KIRMIZI, 0.7)
        panel = paneli_ciz(takip, yorgunluk, test, test_acik, ear, son_earlar,
                           goz_resmi, iyilestirme, karanlik, fps)
        ekran = np.hstack((kare, panel))
        cv2.imshow("Uyku ve Yorgunluk Tespiti", ekran)

        tus = cv2.waitKey(1) & 0xFF
        if tus == ord("q"):
            break
        if tus == ord("k"):
            takip.kalibrasyon_baslat()
            test.iptal()
        if tus == ord("i"):
            iyilestirme = not iyilestirme
        if tus == ord("t"):
            test_acik = not test_acik
        if tus == ord("s"):
            resim_kaydet(time.strftime("ekran_%Y%m%d_%H%M%S.png"), ekran)

    alarm.ayarla(None)
    kaynak.release()
    cv2.destroyAllWindows()
    if ilk is not None:
        rapor_kaydet(gecmis, olaylar, simdi - ilk, takip.esik, en_yuksek, test.tepkiler)


if __name__ == "__main__":
    main()
