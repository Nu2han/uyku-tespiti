import io
import threading
import time
import wave

import numpy as np

ORNEKLEME = 44100
SEVIYE_SAYISI = 10
EN_KISIK_DB = -24         
try:
    import winsound
except ImportError:      
    winsound = None


def seviye_db(seviye):

    return EN_KISIK_DB * (1 - seviye / (SEVIYE_SAYISI - 1))


def bip_uret(seviye):

    frekans = 900 + 120 * seviye                 
    t = np.arange(int(ORNEKLEME * 0.35)) / ORNEKLEME
    genlik = 10 ** (seviye_db(seviye) / 20)      
    dalga = genlik * np.sin(2 * np.pi * frekans * t)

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


    def __init__(self):
        self.sesler = [bip_uret(s) for s in range(SEVIYE_SAYISI)]
        self.seviye = 0
        self.acik = threading.Event()
        if winsound:
            threading.Thread(target=self.dongu, daemon=True).start()

    def ayarla(self, seviye):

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
            time.sleep(0.40 - 0.04 * seviye)


def kisa_bip():

    if winsound:
        threading.Thread(target=winsound.Beep, args=(800, 300), daemon=True).start()
