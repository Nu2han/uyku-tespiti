# ============================================================
# UYKU TESPITI  (Python + OpenCV + MediaPipe)
#
# Calistirma:
#   python uyku_tespiti.py              -> kamera
#   python uyku_tespiti.py video.mp4    -> video dosyasi
#
# Tuslar:  q = cikis   k = kisiye ozel kalibrasyon (istege bagli)   g = goz paneli ac/kapat
# ============================================================

import sys
import threading
import time

import cv2
import mediapipe as mp
import numpy as np

# ---------------- AYARLAR ----------------
VARSAYILAN_ESIK = 0.18     # EAR bunun altindaysa goz kapali (kalibrasyonsuz)
OLCUM_SURESI = 3.0         # kalibrasyon: 3 sn acik goz, 3 sn kapali goz olculur
GECIS_SURESI = 2.0         # arada gozu kapatmak icin taninan sure
EN_AZ_FARK = 0.04          # acik ve kapali deger bundan yakinsa kalibrasyon gecersiz
YUMUSATMA = 5              # son 5 karenin ortancasi alinir (titremeyi onler)
UYKU_SURESI = 1.5          # goz bu kadar saniye kapali kalirsa uyku alarmi
ESNEME_ESIGI = 0.60        # agiz acikligi orani bunun ustundeyse agiz acik
ESNEME_SURESI = 1.0        # agiz bu kadar saniye acik kalirsa esneme

# MediaPipe yuzde 468 nokta bulur. Bize sadece goz ve agiz noktalari lazim.
# Sira: p1 (kose), p2, p3 (ust kapak), p4 (kose), p5, p6 (alt kapak)
GOZ_1 = [33, 160, 158, 133, 153, 144]
GOZ_2 = [362, 385, 387, 263, 373, 380]
AGIZ = [78, 13, 308, 14]   # sol kose, ust dudak, sag kose, alt dudak

YESIL, SARI, KIRMIZI, BEYAZ = (0, 200, 0), (0, 200, 255), (0, 0, 255), (255, 255, 255)


# ---------------- 1) GORUNTU ISLEME ----------------
def isigi_duzelt(kare):
    """Karanlik ortam icin: sadece parlaklik kanalina CLAHE uygular."""
    l, a, b = cv2.split(cv2.cvtColor(kare, cv2.COLOR_BGR2LAB))
    l = cv2.createCLAHE(clipLimit=2.0, tileGridSize=(8, 8)).apply(l)
    return cv2.cvtColor(cv2.merge((l, a, b)), cv2.COLOR_LAB2BGR)


def goz_paneli(kare, goz):
    """Gozu kesip gri -> esikleme -> morfoloji adimlarini yan yana gosterir.
    Sadece gosterim icindir, uyku kararini etkilemez."""
    x, y, w, h = cv2.boundingRect(goz.astype(np.int32))
    pay = w // 3
    kesit = kare[max(0, y - pay):y + h + pay, max(0, x - pay):x + w + pay]
    if kesit.size == 0:
        return None
    gri = cv2.cvtColor(cv2.resize(kesit, (160, 100)), cv2.COLOR_BGR2GRAY)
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


# ---------------- 3) KARAR ----------------
class UykuTakip:
    """Her karede EAR ve agiz oranini alir, kisinin durumunu soyler."""

    def __init__(self):
        self.sifirla()

    def sifirla(self):
        self.baslangic = None       # kalibrasyonun basladigi an
        self.acik_olcum = []        # gozler acikken toplanan EAR degerleri
        self.kapali_olcum = []      # gozler kapaliyken toplanan EAR degerleri
        self.acik = self.kapali = None   # iki olcumun ortancasi
        self.son_earlar = []        # yumusatma icin son kareler
        self.esik = VARSAYILAN_ESIK # kapali goz esigi (None = kalibrasyon suruyor)
        self.kapanma_ani = None     # gozun kapandigi an (aciksa None)
        self.agiz_ani = None        # agzin acildigi an (kapaliysa None)
        self.esneme_sayildi = False
        self.kapali_sure = 0.0
        self.kirpma = 0
        self.esneme = 0

    def kalibrasyon_baslat(self):
        self.sifirla()
        self.esik = None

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

        if self.acik_olcum and self.kapali_olcum:
            self.acik = float(np.median(self.acik_olcum))
            self.kapali = float(np.median(self.kapali_olcum))
            print(f"Acik goz: {self.acik:.3f}   Kapali goz: {self.kapali:.3f}")
            if self.acik - self.kapali >= EN_AZ_FARK:
                self.esik = (self.acik + self.kapali) / 2
                return "KALIBRASYON BITTI"

        print("Kalibrasyon olmadi, varsayilan esik kullaniliyor.")
        self.esik = VARSAYILAN_ESIK
        return "KALIBRASYON BITTI"

    def guncelle(self, ear, agiz, simdi):
        # Yuz bulunamadi. Goz kapaliyken kaybolduysa bas dusmus olabilir:
        # sure saymaya devam eder. Goz acikken kaybolduysa kisi cekilmistir.
        if ear is None:
            if self.kapanma_ani is None:
                return "YUZ YOK"
            self.kapali_sure = simdi - self.kapanma_ani
            return "UYUYOR" if self.kapali_sure >= UYKU_SURESI else "GOZ KAPALI"

        # Titremeyi azalt: son birkac karenin ortancasini kullan
        self.son_earlar = (self.son_earlar + [ear])[-YUMUSATMA:]
        ear = float(np.median(self.son_earlar))

        if self.esik is None:
            return self.kalibrasyon(ear, simdi)

        # Esneme
        if agiz > ESNEME_ESIGI:
            if self.agiz_ani is None:
                self.agiz_ani = simdi
            if simdi - self.agiz_ani >= ESNEME_SURESI and not self.esneme_sayildi:
                self.esneme += 1
                self.esneme_sayildi = True
        else:
            self.agiz_ani = None
            self.esneme_sayildi = False

        # Goz kapali mi, ne kadar suredir?
        if ear < self.esik:
            if self.kapanma_ani is None:
                self.kapanma_ani = simdi
            self.kapali_sure = simdi - self.kapanma_ani
            return "UYUYOR" if self.kapali_sure >= UYKU_SURESI else "GOZ KAPALI"

        # Goz acik. Az once kisa sureli kapandiysa bu bir kirpmadir.
        if self.kapanma_ani is not None and self.kapali_sure < UYKU_SURESI:
            self.kirpma += 1
        self.kapanma_ani = None
        self.kapali_sure = 0.0
        return "ESNIYOR" if self.esneme_sayildi else "UYANIK"


# ---------------- 4) ALARM ----------------
alarm_acik = threading.Event()


def kisa_bip():
    """Kalibrasyonda 'kapat' ve 'ac' isareti. Gozu kapali kisi sesi duyar."""
    try:
        import winsound
        threading.Thread(target=winsound.Beep, args=(800, 300), daemon=True).start()
    except ImportError:
        pass


def alarm_dongusu():
    """Ayri is parcaciginda calisir; boylece bip sesi goruntuyu dondurmaz."""
    try:
        import winsound
    except ImportError:          # Windows degilse ses yok, ekranda uyari var
        return
    while True:
        alarm_acik.wait()
        winsound.Beep(1500, 400)


# ---------------- 5) EKRAN ----------------
def yaz(kare, metin, yer, renk=BEYAZ, boy=0.6):
    cv2.putText(kare, metin, yer, cv2.FONT_HERSHEY_SIMPLEX, boy, (0, 0, 0), 4, cv2.LINE_AA)
    cv2.putText(kare, metin, yer, cv2.FONT_HERSHEY_SIMPLEX, boy, renk, 1, cv2.LINE_AA)


def ekrani_ciz(kare, takip, durum, ear, nokta_gruplari, panel):
    yuk, gen = kare.shape[:2]
    renk = {"UYANIK": YESIL, "UYUYOR": KIRMIZI}.get(durum, SARI)

    for grup in nokta_gruplari:
        cv2.polylines(kare, [grup.astype(np.int32)], True, renk, 1, cv2.LINE_AA)

    yaz(kare, f"Durum: {durum}", (15, 30), renk, 0.8)
    if takip.esik is None:
        yaz(kare, "Kalibrasyon: 1. bipte gozunu kapat, 2. bipte ac", (15, 60))
    if ear is not None:
        esik = "-" if takip.esik is None else f"{takip.esik:.2f}"
        yaz(kare, f"EAR: {ear:.2f}   Esik: {esik}", (15, 90))
    yaz(kare, f"Kapali sure: {takip.kapali_sure:.1f} sn", (15, 115))
    yaz(kare, f"Kirpma: {takip.kirpma}   Esneme: {takip.esneme}", (15, 140))

    if durum == "UYUYOR":
        cv2.rectangle(kare, (0, 0), (gen - 1, yuk - 1), KIRMIZI, 12)
        yaz(kare, "UYAN!", (gen // 2 - 90, yuk // 2), KIRMIZI, 2.0)

    if panel is not None:
        ph, pw = panel.shape[:2]
        if ph + 10 < yuk and pw + 10 < gen:
            kare[yuk - ph - 10:yuk - 10, 10:10 + pw] = panel
            yaz(kare, "gri | esikleme | morfoloji", (12, yuk - ph - 18), BEYAZ, 0.5)


# ---------------- 6) ANA PROGRAM ----------------
def main():
    dosya = sys.argv[1] if len(sys.argv) > 1 else None
    kaynak = cv2.VideoCapture(dosya if dosya else 0)
    if not kaynak.isOpened():
        print("Kamera ya da video acilamadi. Kamerayi kullanan baska program var mi?")
        return
    fps = kaynak.get(cv2.CAP_PROP_FPS) or 30

    yuz_bulucu = mp.solutions.face_mesh.FaceMesh(
        max_num_faces=1, refine_landmarks=True,
        min_detection_confidence=0.5, min_tracking_confidence=0.5)

    threading.Thread(target=alarm_dongusu, daemon=True).start()
    takip = UykuTakip()
    panel_acik = True
    onceki = None
    kare_no = 0

    while True:
        var, kare = kaynak.read()
        if not var:
            break
        kare_no += 1
        simdi = kare_no / fps if dosya else time.time()
        if not dosya:
            kare = cv2.flip(kare, 1)         # ayna goruntusu

        kare = isigi_duzelt(kare)
        yuk, gen = kare.shape[:2]
        sonuc = yuz_bulucu.process(cv2.cvtColor(kare, cv2.COLOR_BGR2RGB))

        ear, agiz, gruplar, panel = None, 0.0, [], None
        if sonuc.multi_face_landmarks:
            noktalar = sonuc.multi_face_landmarks[0].landmark
            # MediaPipe 0-1 arasi deger verir, piksele ceviriyoruz
            piksel = np.array([(n.x * gen, n.y * yuk) for n in noktalar])
            goz1, goz2, agiz_n = piksel[GOZ_1], piksel[GOZ_2], piksel[AGIZ]
            ear = (goz_orani(goz1) + goz_orani(goz2)) / 2
            agiz = agiz_orani(agiz_n)
            gruplar = [goz1, goz2, agiz_n]
            if panel_acik:
                panel = goz_paneli(kare, goz1)

        durum = takip.guncelle(ear, agiz, simdi)
        if durum != onceki and durum in ("SIMDI GOZLERI KAPAT", "KALIBRASYON BITTI"):
            kisa_bip()
        onceki = durum

        if durum == "UYUYOR":
            alarm_acik.set()
        else:
            alarm_acik.clear()

        ekrani_ciz(kare, takip, durum, ear, gruplar, panel)
        cv2.imshow("Uyku Tespiti", kare)

        tus = cv2.waitKey(1) & 0xFF
        if tus == ord("q"):
            break
        if tus == ord("k"):
            takip.kalibrasyon_baslat()
        if tus == ord("g"):
            panel_acik = not panel_acik

    alarm_acik.clear()
    kaynak.release()
    cv2.destroyAllWindows()


if __name__ == "__main__":
    main()
