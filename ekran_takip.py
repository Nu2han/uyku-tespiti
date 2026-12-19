# ============================================================
# 4. EKRAN: CANLI TAKIP
# Kameradan gelen her kare motor.py'ye verilir, sonuclar kartlara yazilir.
# Tuslar: k = kalibrasyon, i = goruntu iyilestirme, t = uyanma testi
# ============================================================

import math
import time
import tkinter as tk

import cv2
import customtkinter as ctk
from PIL import Image, ImageTk

from alarm import SEVIYE_SAYISI, kisa_bip, seviye_db
from ekran_surucu import sure_yazisi
from motor import Motor
import tema
from tema import Ekran, avatar, buton, etiket, kart, mod_dugmesi, yazi
from uyanma_testi import KIRPMA_HEDEFI

KAMERA_GEN, KAMERA_YUK = 560, 420


def seviye_yazisi(seviye):
    """Yorgunluk seviyesinin ekrandaki adi ve rengi."""
    return {"DINC": ("Dinç", tema.VURGU), "YORGUN": ("Yorgun", tema.SARI),
            "COK YORGUN": ("Çok yorgun", tema.KIRMIZI)}[seviye]
GOREV_YAZISI = {"KIRP": f"{KIRPMA_HEDEFI} kez göz kırp", "AGIZ": "Ağzını aç", "EG": "Başını yana eğ"}


class TakipEkrani(Ekran):
    def __init__(self, uygulama, devir=None):
        """devir: gunduz/gece modu degisince eski ekrandan devralinan kamera ve motor."""
        super().__init__(uygulama)
        self.surucu, self.risk = self.uyg.surucu, self.uyg.yolculuk
        self.son_yazilar = {}
        self.calisiyor = False
        self.devredildi = False
        self.kare_no = 0
        self.oneri_gosterildi = False
        self.oneri_metni = None

        self.grid_columnconfigure(1, weight=1)
        self.grid_rowconfigure(0, weight=1)
        self.sol_sutun().grid(row=0, column=0, sticky="ns", padx=(0, 14))
        self.orta_sutun().grid(row=0, column=1, sticky="nsew")
        self.sag_sutun().grid(row=0, column=2, sticky="ns", padx=(14, 0))

        for tus, is_ in (("k", self.kalibrasyon), ("i", self.iyilestirme_degistir),
                         ("t", self.test_degistir)):
            self.uyg.bind(f"<KeyPress-{tus}>", lambda _, f=is_: f())
        self.uyg.bind("<space>", lambda _: self.iyiyim())       # bosluk tusu = "Iyiyim"

        if devir:                                    # yolculuk kesilmeden devam eder
            self.__dict__.update(devir)
            if not self.motor.iyilestirme:
                self.iyilestirme.deselect()
            if not self.motor.test_acik:
                self.test.deselect()
            if self.oneri_metni:
                self.oneri_goster(self.oneri_metni)
            if self.oneri_gosterildi:
                self.degistir_vurgula()
            self.calisiyor = True
            self.after(10, self.dongu)
            return

        # Kamera ve motor
        self.kamera = cv2.VideoCapture(self.uyg.kaynak)
        if not self.kamera.isOpened():
            self.kamera_resmi.configure(text="Kamera açılamadı.\nKamerayı kullanan başka program var mı?")
            return
        self.video_fps = self.kamera.get(cv2.CAP_PROP_FPS) or 30
        self.motor = Motor(self.risk["uyku_suresi"])
        self.mola_ani = self.risk["mola_dk"] * 60
        self.calisiyor = True
        self.after(10, self.dongu)

    # ---------------- Yerlesim ----------------
    def sol_sutun(self):
        s = kart(self, width=250)
        s.grid_propagate(False)
        s.pack_propagate(False)
        avatar(s, self.surucu, 84).pack(pady=(24, 8))
        etiket(s, self.surucu["ad"], 19, kalin=True).pack()
        alt = "  ·  ".join(x for x in (self.surucu["plaka"], f"Ehliyet {self.surucu['ehliyet']}") if x)
        etiket(s, alt, 13, tema.SOLUK).pack()
        self.durum_hapi = ctk.CTkLabel(s, text="Başlıyor", font=yazi(15, True), corner_radius=18,
                                       fg_color=tema.VURGU, text_color=tema.BEYAZ, height=36, width=180)
        self.durum_hapi.pack(pady=14)

        ctk.CTkFrame(s, height=1, fg_color=tema.CIZGI).pack(fill="x", padx=20)
        etiket(s, "Sürüş süresi", 13, tema.SOLUK).pack(anchor="w", padx=22, pady=(12, 0))
        self.sure = etiket(s, "00:00:00", 30, kalin=True)
        self.sure.pack(anchor="w", padx=20)
        self.mola = etiket(s, "", 12, tema.SOLUK)
        self.mola.pack(anchor="w", padx=22)
        renk = {"DÜŞÜK": tema.VURGU, "ORTA": tema.SARI, "YÜKSEK": tema.KIRMIZI}[self.risk["seviye"]]
        etiket(s, f"Yol öncesi risk: %{self.risk['puan']} {self.risk['seviye'].capitalize()}", 13,
               renk, kalin=True).pack(anchor="w", padx=22, pady=(8, 12))

        ctk.CTkFrame(s, height=1, fg_color=tema.CIZGI).pack(fill="x", padx=20)
        self.iyilestirme = ctk.CTkSwitch(s, text="Görüntü iyileştirme", font=yazi(13),
                                         progress_color=tema.VURGU, command=self.iyilestirme_degistir)
        self.iyilestirme.select()
        self.iyilestirme.pack(anchor="w", padx=22, pady=(12, 4))
        self.test = ctk.CTkSwitch(s, text="Uyanma testi", font=yazi(13), progress_color=tema.VURGU,
                                  command=self.test_degistir)
        self.test.select()
        self.test.pack(anchor="w", padx=22, pady=4)
        buton(s, "Kalibrasyon (k)", self.kalibrasyon, ana=False, height=34).pack(
            fill="x", padx=20, pady=(6, 0))
        mod_dugmesi(s, self.uyg).pack(fill="x", padx=20, pady=(8, 0))

        self.butonlar = ctk.CTkFrame(s, fg_color="transparent")
        self.butonlar.pack(side="bottom", fill="x", padx=20, pady=20)
        self.bitir_butonu = buton(self.butonlar, "Takibi bitir", lambda: self.bitir(), ana=False)
        self.bitir_butonu.pack(fill="x", side="bottom")
        self.degistir_butonu = buton(self.butonlar, "Sürücü değiştir",
                                     lambda: self.bitir(degistir=True), ana=False)
        self.degistir_butonu.pack(fill="x", side="bottom", pady=(0, 8))
        self.oneri = ctk.CTkFrame(s, fg_color=tema.UYARI_ARKA, corner_radius=12)
        self.oneri_yazisi = etiket(self.oneri, "", 13, tema.UYARI_YAZI, kalin=True, wraplength=190, justify="left")
        self.oneri_yazisi.pack(padx=12, pady=10)
        return s

    def orta_sutun(self):
        o = ctk.CTkFrame(self, fg_color="transparent")
        k = kart(o)
        k.pack(fill="x")
        ust = ctk.CTkFrame(k, fg_color="transparent")
        ust.pack(fill="x", padx=18, pady=(14, 8))
        self.durum = etiket(ust, "Yüz aranıyor", 18, tema.VURGU, kalin=True)
        self.durum.pack(side="left")
        ctk.CTkLabel(ust, text="CANLI", font=yazi(12, True), fg_color=tema.KIRMIZI, corner_radius=12,
                     text_color=tema.BEYAZ, height=26, width=64).pack(side="right")
        self.alarm_yazisi = etiket(ust, "", 14, tema.KIRMIZI, kalin=True)
        self.alarm_yazisi.pack(side="right", padx=12)

        self.bos_kamera = ImageTk.PhotoImage(Image.new("RGB", (KAMERA_GEN, KAMERA_YUK), tema.ARKA))
        self.kamera_resmi = tk.Label(k, image=self.bos_kamera, bg=tema.ARKA, bd=0, compound="center",
                                     fg=tema.YAZI, font=(tema.FONT, 14))
        self.kamera_resmi.pack(padx=18)
        self.acil_kutusu(k)

        self.gorev = ctk.CTkFrame(k, fg_color=tema.KART_ACIK, corner_radius=12, height=50)
        self.gorev.pack(fill="x", padx=18, pady=14)
        self.gorev.pack_propagate(False)
        self.gorev_yazisi = etiket(self.gorev, "", 15)
        self.gorev_yazisi.pack(side="left", padx=16)
        self.gorev_sayac = ctk.CTkLabel(self.gorev, text="", font=yazi(14, True), corner_radius=10,
                                        fg_color=tema.VURGU, text_color=tema.BEYAZ, width=60, height=30)

        g = kart(o)
        g.pack(fill="both", expand=True, pady=(14, 0))
        etiket(g, "Göz açıklığı (EAR)  ·  kırmızı çizgi = eşik", 13, tema.VURGU, kalin=True).pack(
            anchor="w", padx=18, pady=(12, 0))
        self.grafik = tk.Canvas(g, bg=tema.KART, highlightthickness=0, height=110)
        self.grafik.pack(fill="both", expand=True, padx=18, pady=(4, 12))
        return o

    def acil_kutusu(self, ust):
        """Kameranin ustune acilan kirmizi acil durum kutusu. Baslangicta gizli."""
        self.acil = ctk.CTkFrame(ust, fg_color=tema.KIRMIZI, corner_radius=18, width=460, height=330)
        self.acil.pack_propagate(False)
        self.acil_baslik = etiket(self.acil, "", 24, tema.BEYAZ, kalin=True)
        self.acil_baslik.pack(pady=(26, 0))
        self.acil_metin = etiket(self.acil, "", 15, tema.BEYAZ)
        self.acil_metin.pack(pady=(4, 0))
        self.acil_buyuk = etiket(self.acil, "", 60, tema.BEYAZ, kalin=True)
        self.acil_buyuk.pack(pady=(2, 0))
        self.acil_not = etiket(self.acil, "", 13, tema.BEYAZ, justify="center", wraplength=400)
        self.acil_not.pack()
        ctk.CTkButton(self.acil, text="İYİYİM", command=self.iyiyim, height=50, width=220,
                      corner_radius=25, font=yazi(18, True), fg_color=tema.BEYAZ,
                      hover_color="#f3d6d2", text_color=tema.KIRMIZI).pack(side="bottom", pady=22)
        self.buyuk_yazi, self.orta_yazi = yazi(60, True), yazi(30, True)

    def acil_goster(self, s):
        if s["acil"] == "YOK":
            self.acil.place_forget()
            return
        self.acil.place(relx=0.5, rely=0.47, anchor="center")
        kisi = self.surucu.get("acil_ad")
        if s["acil"] == "GERI SAYIM":
            kalan = max(0, math.ceil(s["acil_kalan"]))
            self.yaz(self.acil_baslik, text="ACİL DURUM")
            self.yaz(self.acil_metin, text="Sürücü uyandırılamıyor")
            self.yaz(self.acil_buyuk, text=str(kalan), font=self.buyuk_yazi)
            self.yaz(self.acil_not, text=(f"{kalan} saniye içinde {kisi} bilgilendirilecek." if kisi else
                                          "Acil durum kişisi kayıtlı değil.") + "\nİyiysen düğmeye ya da boşluk tuşuna bas.")
        else:
            self.yaz(self.acil_baslik, text="ACİL DURUM KİŞİSİ BİLGİLENDİRİLDİ" if kisi
                     else "SÜRÜCÜ YANIT VERMİYOR")
            self.yaz(self.acil_metin, text=kisi or "Acil durum kişisi kayıtlı değil")
            self.yaz(self.acil_buyuk, text=self.surucu.get("acil_tel") or "112", font=self.orta_yazi)
            self.yaz(self.acil_not, text="Güvenli bir yerde durun. Gerekirse 112'yi arayın.\n"
                                         "(Simülasyon: program gerçek arama yapmaz.)")

    def iyiyim(self):
        if self.calisiyor:
            self.motor.iyiyim(self.zaman())

    def zaman(self):
        """Kamerada gercek saat, videoda kare sayisindan hesaplanan sure."""
        return self.kare_no / self.video_fps if self.uyg.kaynak != 0 else time.time()

    def sag_sutun(self):
        s = ctk.CTkFrame(self, fg_color="transparent", width=330)
        s.pack_propagate(False)
        y = kart(s)
        y.pack(fill="x")
        etiket(y, "Yorgunluk skoru", 14, tema.SOLUK).pack(anchor="w", padx=20, pady=(14, 0))
        satir = ctk.CTkFrame(y, fg_color="transparent")
        satir.pack(fill="x", padx=18)
        self.yorgunluk = etiket(satir, "%0", 46, tema.VURGU, kalin=True)
        self.yorgunluk.pack(side="left")
        self.seviye = etiket(satir, "Dinç", 17, tema.VURGU, kalin=True)
        self.seviye.pack(side="right", pady=(14, 0))
        self.cubuk = ctk.CTkProgressBar(y, height=10, corner_radius=5, fg_color=tema.KART_ACIK,
                                        progress_color=tema.VURGU)
        self.cubuk.set(0)
        self.cubuk.pack(fill="x", padx=20, pady=(0, 16))

        izgara = ctk.CTkFrame(s, fg_color="transparent")
        izgara.pack(fill="x", pady=10)
        izgara.grid_columnconfigure((0, 1), weight=1, uniform="k")
        self.kutular = {}
        for i, (ad, baslik) in enumerate((("alarm", "Alarm"), ("ear", "EAR"), ("perclos", "PERCLOS"),
                                          ("kirpma", "Göz kırpma"), ("esneme", "Esneme"),
                                          ("uyku", "Uyku / baş düşmesi"))):
            kutu = kart(izgara, height=78, width=150)
            kutu.grid(row=i // 2, column=i % 2, sticky="nsew", padx=(0 if i % 2 == 0 else 5, 5 if i % 2 == 0 else 0), pady=5)
            kutu.pack_propagate(False)
            etiket(kutu, baslik, 12, tema.SOLUK).pack(anchor="w", padx=14, pady=(8, 0))
            deger = etiket(kutu, "-", 22, kalin=True)
            deger.pack(anchor="w", padx=14)
            alt = etiket(kutu, "", 11, tema.SOLUK)
            alt.pack(anchor="w", padx=14)
            self.kutular[ad] = (deger, alt)

        o = kart(s)
        o.pack(fill="x")
        etiket(o, "Son olaylar", 14, tema.VURGU, kalin=True).pack(anchor="w", padx=18, pady=(12, 4))
        self.olaylar = etiket(o, "Henüz olay yok", 13, tema.SOLUK, justify="left", anchor="w")
        self.olaylar.pack(fill="x", padx=18, pady=(0, 12))

        p = kart(s)
        p.pack(fill="x", pady=(10, 0))
        etiket(p, "Göz bölgesi:  gri  |  eşikleme  |  morfoloji", 12, tema.SOLUK).pack(
            anchor="w", padx=14, pady=(10, 4))
        self.bos_goz = ImageTk.PhotoImage(Image.new("RGB", (290, 60), tema.KART_ACIK))
        self.goz_resmi = tk.Label(p, image=self.bos_goz, bg=tema.KART, bd=0)
        self.goz_resmi.pack(padx=14, pady=(0, 12))
        return s

    # ---------------- Dongu ----------------
    def dongu(self):
        if not self.calisiyor:
            return
        var, kare = self.kamera.read()
        if not var:                                  # video bitti
            self.bitir()
            return
        self.kare_no += 1
        simdi = self.zaman()
        if self.uyg.kaynak == 0:
            kare = cv2.flip(kare, 1)                 # ayna goruntusu

        sonuc = self.motor.isle(kare, simdi)
        self.kamerayi_goster(sonuc["kare"])
        self.ust_bilgileri_yaz(sonuc)
        if self.kare_no % 3 == 0:                    # kartlari her 3 karede bir guncelle
            self.kartlari_yaz(sonuc, simdi)
        self.after(1, self.dongu)

    def kamerayi_goster(self, kare):
        yuk, gen = kare.shape[:2]
        if gen / yuk > 4 / 3:                        # genis kamerayi 4:3'e kirp
            yeni = int(yuk * 4 / 3)
            kare = kare[:, (gen - yeni) // 2:(gen - yeni) // 2 + yeni]
        kare = cv2.resize(kare, (KAMERA_GEN, KAMERA_YUK))
        self.kamera_foto = ImageTk.PhotoImage(Image.fromarray(cv2.cvtColor(kare, cv2.COLOR_BGR2RGB)))
        self.kamera_resmi.configure(image=self.kamera_foto)

    def yaz(self, etiket_, **ayar):
        """Etiket sadece degistiyse guncellenir (arayuz yavaslamasin diye)."""
        anahtar = str(id(etiket_))
        if self.son_yazilar.get(anahtar) != ayar:
            self.son_yazilar[anahtar] = ayar
            etiket_.configure(**ayar)

    def ust_bilgileri_yaz(self, s):
        self.acil_goster(s)
        renk = tema.KIRMIZI if s["tehlike"] else tema.VURGU if s["durum"] == "UYANIK" else tema.SARI
        self.yaz(self.durum, text=s["durum_yazisi"], text_color=renk)
        hap = {"UYANIK": "UYANIK", "UYUYOR": "UYUYOR", "BAS DUSTU": "BAŞ DÜŞTÜ", "ESNIYOR": "ESNİYOR",
               "GOZ KAPALI": "GÖZ KAPALI", "YUZ YOK": "YÜZ YOK"}.get(s["durum"], "KALİBRASYON")
        hap_rengi = tema.KIRMIZI if s["tehlike"] else tema.VURGU if s["durum"] == "UYANIK" else tema.SARI
        self.yaz(self.durum_hapi, text=hap, fg_color=hap_rengi)

        if s["alarm_seviye"] is None:
            self.yaz(self.alarm_yazisi, text="")
        else:
            self.yaz(self.alarm_yazisi, text=f"ALARM {s['alarm_seviye'] + 1}/{SEVIYE_SAYISI}")

        test = self.motor.test
        if test.asama == "GOREV":
            self.yaz(self.gorev, fg_color=tema.UYARI_ARKA)
            self.yaz(self.gorev_yazisi, text=f"Uyandığını kanıtla:  {GOREV_YAZISI[test.gorev]}",
                     text_color=tema.UYARI_YAZI)
            if test.gorev == "KIRP":
                self.gorev_sayac.pack(side="right", padx=12)
                self.yaz(self.gorev_sayac, text=f"{test.kirpma} / {KIRPMA_HEDEFI}")
            else:
                self.gorev_sayac.pack_forget()
        else:
            self.gorev_sayac.pack_forget()
            self.yaz(self.gorev, fg_color=tema.KART_ACIK)
            metin = ("Kalibrasyon: 1. bipte gözünü kapat, 2. bipte aç" if s["kalibrasyonda"] else
                     "Uyanma testi: uyku algılanınca başlar" if self.motor.test_acik else
                     "Uyanma testi kapalı")
            self.yaz(self.gorev_yazisi, text=metin, text_color=tema.SOLUK)
        if s["goz_resmi"] is not None:
            resim = Image.fromarray(cv2.cvtColor(s["goz_resmi"], cv2.COLOR_BGR2RGB)).resize((290, 60))
            self.goz_foto = ImageTk.PhotoImage(resim)
            self.goz_resmi.configure(image=self.goz_foto)

    def kartlari_yaz(self, s, simdi):
        m = self.motor
        y = m.yorgunluk
        seviye, renk = seviye_yazisi(s["seviye"])
        self.yaz(self.yorgunluk, text=f"%{y.puan:.0f}", text_color=renk)
        self.yaz(self.seviye, text=seviye, text_color=renk)
        self.yaz(self.cubuk, progress_color=renk)
        self.cubuk.set(y.puan / 100)

        def kutu(ad, deger, alt=""):
            self.yaz(self.kutular[ad][0], text=deger)
            self.yaz(self.kutular[ad][1], text=alt)

        a = s["alarm_seviye"]
        kutu("alarm", "Sessiz" if a is None else f"{a + 1} / {SEVIYE_SAYISI}",
             "" if a is None else f"{seviye_db(a):.0f} dB")
        esik = m.takip.esik
        kutu("ear", "-" if s["ear"] is None else f"{s['ear']:.2f}",
             "kalibrasyon" if esik is None else f"eşik {esik:.2f}")
        kutu("perclos", f"%{y.perclos:.1f}", "son 60 sn")
        kutu("kirpma", str(m.takip.sayac["KIRPMA"]), "toplam")
        kutu("esneme", str(m.takip.sayac["ESNEME"]), "toplam")
        kutu("uyku", f"{m.takip.sayac['UYKU']} / {m.takip.sayac['BAS DUSMESI']}", "toplam")

        olaylar = "\n".join(f"{saat}   {yazi_}" for saat, yazi_ in m.son_olaylar[:5])
        self.yaz(self.olaylar, text=olaylar or "Henüz olay yok")

        # Surus suresi ve mola
        gecen = simdi - m.ilk
        sa, kalan = divmod(int(gecen), 3600)
        self.yaz(self.sure, text=f"{sa:02d}:{kalan // 60:02d}:{kalan % 60:02d}")
        self.yaz(self.mola, text=f"Sonraki mola: {sure_yazisi(max(0, self.mola_ani - gecen))} sonra")
        if gecen >= self.mola_ani:
            self.mola_ani += self.risk["mola_dk"] * 60
            self.oneri_goster("Mola zamanı. Güvenli bir yerde durup dinlenin.")
            kisa_bip()

        # Surucu degistirme onerisi
        if not self.oneri_gosterildi and (s["seviye"] == "COK YORGUN" or m.takip.sayac["UYKU"] >= 2):
            self.oneri_gosterildi = True
            self.oneri_goster("Yorgunluk yüksek. Sürücü değiştirmeniz önerilir.")
            self.degistir_vurgula()

        self.grafigi_ciz(esik)

    def degistir_vurgula(self):
        self.degistir_butonu.configure(fg_color=tema.SARI, hover_color=tema.UYARI_YAZI,
                                       text_color=tema.BEYAZ)

    def oneri_goster(self, metin):
        self.oneri_metni = metin
        self.oneri_yazisi.configure(text=metin)
        self.oneri.pack(side="bottom", fill="x", padx=20, before=self.butonlar)

    def grafigi_ciz(self, esik):
        c = self.grafik
        c.delete("all")
        gen, yuk = c.winfo_width(), c.winfo_height()
        degerler = self.motor.gecmis[-150:]
        if gen < 10 or not degerler:
            return
        ust = 0.45
        for d in (0.1, 0.2, 0.3, 0.4):                        # arka cizgiler
            y = yuk - d / ust * yuk
            c.create_line(0, y, gen, y, fill=tema.CIZGI)
        if esik is not None:
            y = yuk - esik / ust * yuk
            c.create_line(0, y, gen, y, fill=tema.KIRMIZI, dash=(6, 4))
        parca = []
        for i, d in enumerate(degerler):
            if d is None:
                if len(parca) >= 4:
                    c.create_line(*parca, fill=tema.VURGU, width=2, smooth=True)
                parca = []
                continue
            parca += [i * gen / 149, yuk - min(d, ust) / ust * yuk]
        if len(parca) >= 4:
            c.create_line(*parca, fill=tema.VURGU, width=2, smooth=True)

    # ---------------- Dugmeler ----------------
    def kalibrasyon(self):
        if self.calisiyor:
            self.motor.takip.kalibrasyon_baslat()
            self.motor.test.iptal()

    def iyilestirme_degistir(self):
        if self.calisiyor:
            self.motor.iyilestirme = not self.motor.iyilestirme
            self.iyilestirme.select() if self.motor.iyilestirme else self.iyilestirme.deselect()

    def test_degistir(self):
        if self.calisiyor:
            self.motor.test_acik = not self.motor.test_acik
            self.test.select() if self.motor.test_acik else self.test.deselect()

    def devret(self):
        """Gunduz/gece modu degisirken yeni ekrana kamera ve motoru verir."""
        self.calisiyor = False
        self.devredildi = True
        alanlar = ("motor", "kamera", "kare_no", "video_fps", "mola_ani", "oneri_gosterildi",
                   "oneri_metni")
        return {ad: getattr(self, ad) for ad in alanlar if hasattr(self, ad)}

    def yolculugu_kaydet(self):
        """Kamerayi kapatir, yolculugu veritabanina yazar. Ozet metnini dondurur."""
        if not self.calisiyor:
            return None
        self.calisiyor = False
        ozet = self.motor.bitir(self.zaman())
        self.kamera.release()
        ozet.update(uyku_saati=self.risk["uyku_saati"], risk=self.risk["puan"])
        self.uyg.db.yolculuk_kaydet(self.surucu["id"], ozet)
        tepki = "" if ozet["ort_tepki"] is None else f"  ·  ortalama tepki {ozet['ort_tepki']:.1f} sn"
        if ozet["acil"]:
            tepki += f"  ·  {ozet['acil']} acil durum bildirimi"
        return (f"{self.surucu['ad']} için yolculuk kaydedildi: {sure_yazisi(ozet['sure_sn'])}  ·  "
                f"{ozet['uyku']} uyku uyarısı  ·  en yüksek yorgunluk %{ozet['en_yuksek']}{tepki}")

    def bitir(self, degistir=False):
        mesaj = self.yolculugu_kaydet()
        self.uyg.goster("surucu", mesaj=mesaj, onceki_id=self.surucu["id"] if degistir else None)

    def kapat(self):
        for tus in "kit":
            self.uyg.unbind(f"<KeyPress-{tus}>")
        self.uyg.unbind("<space>")
        if self.devredildi:                          # kamera yeni ekranda calismaya devam ediyor
            return
        self.yolculugu_kaydet()
        if hasattr(self, "kamera"):
            self.kamera.release()
