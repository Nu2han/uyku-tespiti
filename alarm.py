# ============================================================
# YUKSELEN ALARM
# Kisi uyanmadikca alarm her saniye bir seviye artar:
# ses yukselir (desibel), tizlesir ve biplerin arasi kisalir.
#
# Not: winsound.Beep ses yuksekligini ayarlayamaz. Bu yuzden ses
# dalgasini NumPy ile kendimiz uretip WAV olarak caliyoruz.
# ============================================================

import io
import threading
import time
import wave

import numpy as np

SEVIYE_SAYISI = 10
EN_KISIK_DB = -24          # 1. seviye; son seviye 0 dB (bilgisayarin verebildigi en yuksek)
ORNEKLEME = 44100          # saniyedeki ses ornegi sayisi

try:
    import winsound
except ImportError:        # Windows degilse ses yok, ekranda uyari var
    winsound = None


def seviye_db(seviye):
    """0. seviye -24 dB, 9. seviye 0 dB. Arasi esit adimlarla artar."""
    return EN_KISIK_DB * (1 - seviye / (SEVIYE_SAYISI - 1))


def bip_uret(seviye):
    """Verilen seviyenin bip sesini WAV verisi olarak dondurur."""
    frekans = 900 + 120 * seviye                  # gittikce tizlesir
    t = np.arange(int(ORNEKLEME * 0.35)) / ORNEKLEME
    genlik = 10 ** (seviye_db(seviye) / 20)       # desibeli genlige cevirir
    dalga = genlik * np.sin(2 * np.pi * frekans * t)
    # Basi ve sonu yumusat, yoksa "cit" sesi gelir
    gecis = np.minimum(1, np.minimum(t, t[::-1]) / 0.01)
    veri = (dalga * gecis * 32767).astype(np.int16)

    bellek = io.BytesIO()
    with wave.open(bellek, "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(ORNEKLEME)
        w.writeframes(veri.tobytes())
    return bellek.getvalue()


class Alarm:
    """Ayri is parcaciginda calisir; boylece ses goruntuyu dondurmaz."""

    def __init__(self):
        self.sesler = [bip_uret(s) for s in range(SEVIYE_SAYISI)]
        self.seviye = 0
        self.acik = threading.Event()
        if winsound:
            threading.Thread(target=self.dongu, daemon=True).start()

    def ayarla(self, seviye):
        """seviye None ise susar, sayi ise o seviyede calar."""
        if seviye is None:
            self.acik.clear()
        else:
            self.seviye = int(np.clip(seviye, 0, SEVIYE_SAYISI - 1))
            self.acik.set()

    def dongu(self):
        while True:
            self.acik.wait()
            seviye = self.seviye
            winsound.PlaySound(self.sesler[seviye], winsound.SND_MEMORY)
            time.sleep(0.40 - 0.04 * seviye)      # biplerin arasi kisalir


def kisa_bip():
    """Kalibrasyon isareti ve 'mola ver' uyarisi icin tek bip."""
    if winsound:
        threading.Thread(target=winsound.Beep, args=(800, 300), daemon=True).start()
