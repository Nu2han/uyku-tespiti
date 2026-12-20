import random

KIRPMA_HEDEFI = 3
AGIZ_HEDEFI = 0.50
EGME_HEDEFI = 15
BEKLEME = 5.0
YAVAS_TEPKI = 5.0

GOREVLER = {
    "KIRP": f"{KIRPMA_HEDEFI} KEZ GOZ KIRP",
    "AGIZ": "AGZINI AC",
    "EG": "BASINI YANA EG",
}


class UyanmaTesti:
    def __init__(self):
        self.tepkiler = []
        self.iptal()

    def iptal(self):
        self.asama = "KAPALI"
        self.gorev = None
        self.alarm_ani = None
        self.gorev_ani = None
        self.kirpma = 0

    def guncelle(self, durum, yeni_olaylar, agiz, yan_sapma, simdi):
        if durum in ("UYUYOR", "BAS DUSTU"):
            if self.alarm_ani is None:
                self.alarm_ani = simdi
            self.asama = "UYUYOR"
            return None
        if self.asama == "KAPALI":
            return None
        if durum == "YUZ YOK":
            self.iptal()
            return None

        if self.asama == "UYUYOR":
            if durum == "UYANIK":
                self.gorev_ver(yan_sapma, simdi)
            return None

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
        if yan_sapma < EGME_HEDEFI / 2:
            secenekler.append("EG")
        self.gorev = random.choice(secenekler)
        self.gorev_ani = simdi
        self.kirpma = 0
        self.asama = "GOREV"

    def alarm_seviyesi(self, simdi):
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
