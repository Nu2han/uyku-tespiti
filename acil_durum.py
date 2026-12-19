# ============================================================
# ACIL DURUM
# Alarm en yuksek seviyeye cikmasina ragmen surucu uyanmazsa:
#   1) GERI SAYIM: ekranda buyuk "IYIYIM" dugmesi ve 10 saniye
#   2) BILDIRILDI: surucunun acil durum kisisine haber verilir
#
# Not: Program bilgisayarda calistigi icin gercekten arama yapamaz.
# Bildirim su an ekranda gosterilir (simulasyon).
#
# Akis:  YOK -> (alarm 15 sn en ustte) -> GERI SAYIM -> (10 sn) -> BILDIRILDI
#        "Iyiyim" ya da uyanma testini gecmek her asamada YOK'a dondurur.
# ============================================================

EN_UST_SEVIYE = 9          # alarm.py'deki son seviye (0'dan sayilir)
ACIL_SURESI = 15           # alarm bu kadar saniye en ustte kalirsa geri sayim baslar
GERI_SAYIM = 10            # "Iyiyim"e basmak icin taninan sure


class AcilDurum:
    def __init__(self):
        self.sayi = 0              # oturumdaki bildirim sayisi
        self.sifirla()

    def sifirla(self):
        self.asama = "YOK"
        self.en_ust_ani = None     # alarmin en ust seviyeye ciktigi an
        self.sayim_ani = None      # geri sayimin basladigi an

    def guncelle(self, alarm_seviye, simdi):
        """Asamayi gunceller. Yeni bir sey olduysa olayin adini dondurur."""
        if self.asama == "BILDIRILDI":         # surucu "Iyiyim" diyene kadar ekranda kalir
            return None
        if alarm_seviye is None:               # alarm sustu = surucu uyanma testini gecti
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

        # GERI SAYIM asamasi
        if self.kalan(simdi) <= 0:
            self.asama = "BILDIRILDI"
            self.sayi += 1
            return "BILDIRILDI"
        return None

    def kalan(self, simdi):
        return GERI_SAYIM - (simdi - self.sayim_ani)

    def iyiyim(self):
        """Surucu dugmeye bastiginda. Asama YOK'a doner."""
        onceki = self.asama
        self.sifirla()
        return onceki
