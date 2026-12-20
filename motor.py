import time

import cv2
import mediapipe as mp
import numpy as np

import tema
import uyku_tespiti_pro as pro
from acil_durum import AcilDurum
from alarm import Alarm, kisa_bip
from uyanma_testi import YAVAS_TEPKI, UyanmaTesti

DURUM_YAZISI = {
    "UYANIK": "Uyanık", "GOZ KAPALI": "Göz kapalı", "UYUYOR": "UYUYOR!",
    "BAS DUSTU": "BAŞ DÜŞTÜ!", "ESNIYOR": "Esniyor", "YUZ YOK": "Yüz bulunamadı",
    "GOZLERI ACIK TUT": "Kalibrasyon: gözlerini açık tut",
    "SIMDI GOZLERI KAPAT": "Kalibrasyon: şimdi gözlerini kapat",
    "KAPALI TUT": "Kalibrasyon: kapalı tut", "KALIBRASYON BITTI": "Kalibrasyon bitti",
}
OLAY_YAZISI = {"ESNEME": "Esneme algılandı", "UYKU": "Uyku uyarısı",
               "BAS DUSMESI": "Baş düşmesi", "YAVAS TEPKI": "Yavaş tepki"}


def bgr(renk):
    return tuple(int(renk[i:i + 2], 16) for i in (5, 3, 1))


class Motor:
    def __init__(self, uyku_suresi):
        pro.UYKU_SURESI = uyku_suresi
        self.yuz_bulucu = mp.solutions.face_mesh.FaceMesh(
            max_num_faces=1, refine_landmarks=True,
            min_detection_confidence=0.5, min_tracking_confidence=0.5)
        self.takip, self.yorgunluk = pro.UykuTakip(), pro.Yorgunluk()
        self.test, self.alarm, self.acil = UyanmaTesti(), Alarm(), AcilDurum()
        self.iyilestirme = self.test_acik = True
        self.gecmis, self.olaylar = [], []
        self.son_olaylar = []
        self.ilk = None
        self.en_yuksek = 0.0
        self.onceki_durum = self.onceki_seviye = None

    def olay_yaz(self, simdi, ad, yazi):
        self.olaylar.append((simdi - self.ilk, ad))
        self.son_olaylar.insert(0, (time.strftime("%H:%M:%S"), yazi))
        del self.son_olaylar[6:]

    def isle(self, kare, simdi):
        if self.ilk is None:
            self.ilk = simdi
        oran = pro.YUKSEKLIK / kare.shape[0]
        kare = cv2.resize(kare, (int(kare.shape[1] * oran), pro.YUKSEKLIK))
        karanlik = False
        if self.iyilestirme:
            kare, karanlik = pro.goruntuyu_iyilestir(kare)
        yuk, gen = kare.shape[:2]

        sonuc = self.yuz_bulucu.process(cv2.cvtColor(kare, cv2.COLOR_BGR2RGB))
        ear, agiz, bas, gruplar, goz_resmi = None, 0.0, None, [], None
        if sonuc.multi_face_landmarks:
            n = sonuc.multi_face_landmarks[0].landmark
            nokta3d = np.array([(p.x * gen, p.y * yuk, p.z * gen) for p in n])
            piksel = nokta3d[:, :2]
            goz1, goz2, agiz_n = piksel[pro.GOZ_1], piksel[pro.GOZ_2], piksel[pro.AGIZ]
            ear = (pro.goz_orani(goz1) + pro.goz_orani(goz2)) / 2
            agiz = pro.agiz_orani(agiz_n)
            bas = pro.bas_acilari(nokta3d)
            gruplar = [goz1, goz2, agiz_n]
            goz_resmi = pro.goz_paneli(kare, goz1)

        durum = self.takip.guncelle(ear, agiz, bas, simdi)
        yeni = list(self.takip.yeni_olaylar)
        kalibrasyonda = self.takip.esik is None

        tepki = self.test.guncelle(durum, yeni, agiz, self.takip.yan_sapma, simdi)
        if not self.test_acik and durum not in ("UYUYOR", "BAS DUSTU"):
            self.test.iptal()
        if tepki is not None:
            self.olay_yaz(simdi, f"UYANMA TESTI {tepki:.1f} sn".replace(".", ","),
                          f"Uyanma testi geçildi ({tepki:.1f} sn)")
            if tepki > YAVAS_TEPKI:
                yeni.append("YAVAS TEPKI")

        goz_kapali = self.takip.kapanma_ani is not None and not kalibrasyonda
        self.yorgunluk.guncelle(goz_kapali, yeni, simdi)
        self.en_yuksek = max(self.en_yuksek, self.yorgunluk.puan)
        self.gecmis.append(ear)
        for ad in yeni:
            if ad in OLAY_YAZISI:
                self.olay_yaz(simdi, ad, OLAY_YAZISI[ad])
            else:
                self.olaylar.append((simdi - self.ilk, ad))

        seviye = self.yorgunluk.seviye()[0]
        alarm_seviye = self.test.alarm_seviyesi(simdi)
        self.alarm.ayarla(alarm_seviye)
        if alarm_seviye is None and seviye == "COK YORGUN" and self.onceki_seviye != seviye:
            kisa_bip()
        if durum != self.onceki_durum and durum in ("SIMDI GOZLERI KAPAT", "KALIBRASYON BITTI"):
            kisa_bip()
        self.onceki_durum, self.onceki_seviye = durum, seviye

        acil_olay = self.acil.guncelle(alarm_seviye, simdi)
        if acil_olay == "GERI SAYIM":
            self.olay_yaz(simdi, "ACIL GERI SAYIM", "Acil durum: sürücü yanıt vermiyor")
        elif acil_olay == "BILDIRILDI":
            self.olay_yaz(simdi, "ACIL BILDIRIM", "Acil durum kişisine bildirildi")
        elif acil_olay == "UYANDI":
            self.olay_yaz(simdi, "ACIL IPTAL", "Acil durum iptal: sürücü uyandı")

        tehlike = durum in ("UYUYOR", "BAS DUSTU")
        renk = bgr(tema.KIRMIZI if tehlike else tema.VURGU if durum == "UYANIK" else tema.SARI)
        for grup in gruplar:
            cv2.polylines(kare, [grup.astype(np.int32)], True, renk, 2, cv2.LINE_AA)
        if tehlike:
            cv2.rectangle(kare, (0, 0), (gen - 1, yuk - 1), bgr(tema.KIRMIZI), 10)

        return {"kare": kare, "durum": durum, "durum_yazisi": DURUM_YAZISI.get(durum, durum.title()),
                "tehlike": tehlike, "ear": ear, "goz_resmi": goz_resmi, "karanlik": karanlik,
                "alarm_seviye": alarm_seviye, "gorev": self.test.mesaj(),
                "kalibrasyonda": kalibrasyonda, "seviye": seviye,
                "acil": self.acil.asama, "acil_kalan": (self.acil.kalan(simdi)
                                                         if self.acil.asama == "GERI SAYIM" else None)}

    def iyiyim(self, simdi):
        onceki = self.acil.iyiyim()
        if onceki != "YOK":
            self.olay_yaz(simdi, "ACIL IPTAL", "Sürücü \"İyiyim\" dedi")

    def bitir(self, simdi):
        self.alarm.ayarla(None)
        sure = simdi - self.ilk if self.ilk is not None else 0.0
        if self.ilk is not None:
            pro.rapor_kaydet(self.gecmis, self.olaylar, sure, self.takip.esik,
                             self.en_yuksek, self.test.tepkiler)
        tepkiler = self.test.tepkiler
        return {"sure_sn": sure, "en_yuksek": round(self.en_yuksek),
                "uyku": self.takip.sayac["UYKU"], "bas_dusmesi": self.takip.sayac["BAS DUSMESI"],
                "esneme": self.takip.sayac["ESNEME"], "acil": self.acil.sayi,
                "ort_tepki": sum(tepkiler) / len(tepkiler) if tepkiler else None}
