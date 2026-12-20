EN_UST_SEVIYE = 9
ACIL_SURESI = 15
GERI_SAYIM = 10


class AcilDurum:
    def __init__(self):
        self.sayi = 0
        self.sifirla()

    def sifirla(self):
        self.asama = "YOK"
        self.en_ust_ani = None
        self.sayim_ani = None

    def guncelle(self, alarm_seviye, simdi):
        if self.asama == "BILDIRILDI":
            return None
        if alarm_seviye is None:
            if self.asama == "GERI SAYIM":
                self.sifirla()
                return "UYANDI"
            self.sifirla()
            return None

        if self.asama == "YOK":
            if alarm_seviye < EN_UST_SEVIYE:
                self.en_ust_ani = None
                return None
            if self.en_ust_ani is None:
                self.en_ust_ani = simdi
            if simdi - self.en_ust_ani >= ACIL_SURESI:
                self.asama = "GERI SAYIM"
                self.sayim_ani = simdi
                return "GERI SAYIM"
            return None

        if self.kalan(simdi) <= 0:
            self.asama = "BILDIRILDI"
            self.sayi += 1
            return "BILDIRILDI"
        return None

    def kalan(self, simdi):
        return GERI_SAYIM - (simdi - self.sayim_ani)

    def iyiyim(self):
        onceki = self.asama
        self.sifirla()
        return onceki
