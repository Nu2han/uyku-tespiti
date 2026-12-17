# ============================================================
# UYANMA TESTI
# Uyuyan kisi gozunu bir an acip tekrar uyuyabilir. Bu yuzden gozun
# acilmasi alarmi susturmaz: kisi rastgele secilen kucuk bir gorevi
# yaparak uyandigini kanitlar. Gorevi ne kadar surede yaptigi da
# (tepki suresi) olculur.
#
# Akis:  KAPALI -> (uyku) -> UYUYOR -> (goz acildi) -> GOREV -> KAPALI
# ============================================================

import random

KIRPMA_HEDEFI = 3          # kac kez goz kirpmasi istenir
AGIZ_HEDEFI = 0.50         # agiz acikligi orani
EGME_HEDEFI = 15           # bas kac derece yana egilecek
BEKLEME = 5.0              # gorev bu kadar saniyede bitmezse ses yeniden yukselir
YAVAS_TEPKI = 5.0          # bundan uzun suren tepki yorgunluk puanina eklenir

GOREVLER = {
    "KIRP": f"{KIRPMA_HEDEFI} KEZ GOZ KIRP",
    "AGIZ": "AGZINI AC",
    "EG": "BASINI YANA EG",
}


class UyanmaTesti:
    def __init__(self):
        self.tepkiler = []         # oturumdaki butun tepki sureleri
        self.iptal()

    def iptal(self):
        self.asama = "KAPALI"
        self.gorev = None
        self.alarm_ani = None      # uykunun basladigi an
        self.gorev_ani = None      # gorevin verildigi an
        self.kirpma = 0

    def guncelle(self, durum, yeni_olaylar, agiz, yan_sapma, simdi):
        """Gorev bu karede bittiyse tepki suresini, yoksa None dondurur."""
        if durum in ("UYUYOR", "BAS DUSTU"):
            if self.alarm_ani is None:
                self.alarm_ani = simdi
            self.asama = "UYUYOR"      # gorev sirasinda tekrar uyursa da buraya doner
            return None
        if self.asama == "KAPALI":
            return None
        if durum == "YUZ YOK":         # kisi kalkip gitti
            self.iptal()
            return None

        if self.asama == "UYUYOR":
            if durum == "UYANIK":
                self.gorev_ver(yan_sapma, simdi)
            return None

        # GOREV asamasi
        self.kirpma += yeni_olaylar.count("KIRPMA")
        tamam = {"KIRP": self.kirpma >= KIRPMA_HEDEFI,
                 "AGIZ": agiz >= AGIZ_HEDEFI,
                 "EG": yan_sapma >= EGME_HEDEFI}[self.gorev]
        if not tamam:
            return None
        tepki = simdi - self.gorev_ani
        self.tepkiler.append(tepki)
        self.iptal()
        return tepki

    def gorev_ver(self, yan_sapma, simdi):
        secenekler = ["KIRP", "AGIZ"]
        if yan_sapma < EGME_HEDEFI / 2:    # bas zaten egikse bu gorev verilmez
            secenekler.append("EG")
        self.gorev = random.choice(secenekler)
        self.gorev_ani = simdi
        self.kirpma = 0
        self.asama = "GOREV"

    def alarm_seviyesi(self, simdi):
        """Uyurken her saniye bir seviye artar. Gorev verilince kisilir,
        gorev 5 saniyede bitmezse yeniden yukselmeye baslar."""
        if self.asama == "UYUYOR":
            return min(int(simdi - self.alarm_ani), 9)
        if self.asama == "GOREV":
            return min(max(0, int(simdi - self.gorev_ani - BEKLEME)), 9)
        return None

    def mesaj(self):
        if self.asama != "GOREV":
            return None
        ek = f" ({self.kirpma}/{KIRPMA_HEDEFI})" if self.gorev == "KIRP" else ""
        return GOREVLER[self.gorev] + ek
