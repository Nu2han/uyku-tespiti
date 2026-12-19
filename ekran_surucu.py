# ============================================================
# 1. EKRAN: SURUCU SECIMI  (+ surucu ekleme / duzenleme formu)
# ============================================================

import os
import tkinter as tk
from tkinter import filedialog, messagebox

import cv2
import customtkinter as ctk
from PIL import Image, ImageOps, ImageTk

import tema
from tema import Ekran, avatar, buton, etiket, kart, ust_bar, yazi
from veritabani import FOTO_KLASORU

EHLIYETLER = ["B", "A", "A2", "A1", "BE", "C", "CE", "C1", "D", "D1", "M"]


def sure_yazisi(saniye):
    dakika = round(saniye / 60)
    return f"{dakika} dk" if dakika < 60 else f"{dakika // 60} sa {dakika % 60} dk"


class SurucuEkrani(Ekran):
    def __init__(self, uygulama, mesaj=None, onceki_id=None):
        super().__init__(uygulama)
        self.onceki_id = onceki_id
        ust_bar(self, 0).pack(fill="x", pady=(0, 18))

        if mesaj:
            kutu = ctk.CTkFrame(self, fg_color=tema.SECILI, corner_radius=12)
            kutu.pack(fill="x", pady=(0, 14))
            etiket(kutu, mesaj, 14).pack(anchor="w", padx=18, pady=12)

        etiket(self, "Kim araç kullanacak?", 26, kalin=True).pack(anchor="w")
        alt = ("Yorgunluk yüksek olduğu için sürücü değişikliği önerildi. Dinç bir sürücü seçin."
               if onceki_id else "Bir sürücü seçin ya da yeni sürücü ekleyin.")
        etiket(self, alt, 14, tema.SOLUK).pack(anchor="w", pady=(2, 14))

        liste = ctk.CTkScrollableFrame(self, fg_color="transparent")
        liste.pack(fill="both", expand=True)
        for sutun in range(3):
            liste.grid_columnconfigure(sutun, weight=1, uniform="kart")

        suruculer = self.uyg.db.suruculer()
        for i, surucu in enumerate(suruculer):
            self.surucu_karti(liste, surucu).grid(row=i // 3, column=i % 3, padx=8, pady=8, sticky="nsew")
        yeni = self.yeni_karti(liste)
        yeni.grid(row=len(suruculer) // 3, column=len(suruculer) % 3, padx=8, pady=8, sticky="nsew")

    def surucu_karti(self, ust, surucu):
        k = kart(ust)
        if surucu["id"] == self.onceki_id:
            etiket(k, "Az önce sürdü", 12, tema.SARI, kalin=True).pack(anchor="e", padx=14, pady=(10, 0))
        avatar(k, surucu, 76).pack(pady=(16, 8))
        etiket(k, surucu["ad"], 18, kalin=True).pack()
        etiket(k, f"{surucu['yas']} yaş  ·  Ehliyet {surucu['ehliyet']}", 13, tema.SOLUK).pack()
        if surucu["plaka"]:
            ctk.CTkLabel(k, text=surucu["plaka"], font=yazi(13, True), fg_color=tema.KART_ACIK,
                         corner_radius=8, height=28, width=110).pack(pady=8)

        son = self.uyg.db.son_yolculuk(surucu["id"])
        if son:
            metin = (f"Son yolculuk: {son['tarih']}\n{sure_yazisi(son['sure_sn'])}  ·  "
                     f"{son['uyku']} uyku uyarısı  ·  yorgunluk %{son['en_yuksek']}")
        else:
            metin = "Henüz yolculuk yok"
        etiket(k, metin, 12, tema.SOLUK, justify="center").pack(pady=(2, 10))

        satir = ctk.CTkFrame(k, fg_color="transparent")
        satir.pack(fill="x", padx=16, pady=(0, 16))
        buton(satir, "Seç", lambda: self.sec(surucu), width=100).pack(side="left", expand=True, fill="x")
        buton(satir, "Düzenle", lambda: self.uyg.goster("form", surucu=surucu), ana=False,
              width=80).pack(side="left", padx=6)
        buton(satir, "Sil", lambda: self.sil(surucu), ana=False, width=50,
              text_color=tema.KIRMIZI).pack(side="left")
        return k

    def yeni_karti(self, ust):
        k = ctk.CTkFrame(ust, fg_color="transparent", border_width=2, border_color=tema.CIZGI,
                         corner_radius=16)
        ic = ctk.CTkFrame(k, fg_color="transparent")
        ic.place(relx=0.5, rely=0.5, anchor="center")
        etiket(ic, "+", 44, tema.VURGU, kalin=True).pack()
        buton(ic, "Yeni sürücü ekle", lambda: self.uyg.goster("form"), width=180).pack(pady=(6, 0))
        k.configure(height=300)
        return k

    def sec(self, surucu):
        self.uyg.surucu = surucu
        self.uyg.goster("saglik")

    def sil(self, surucu):
        if messagebox.askyesno("Sürücüyü sil", f"{surucu['ad']} ve bütün yolculukları silinsin mi?"):
            self.uyg.db.surucu_sil(surucu["id"])
            self.uyg.goster("surucu")


class SurucuFormu(Ekran):
    """Yeni surucu ekler ya da var olani duzenler. Fotograf kameradan cekilebilir."""

    def __init__(self, uygulama, surucu=None):
        super().__init__(uygulama)
        self.surucu = surucu or {}
        self.kamera = None
        self.yeni_foto = None          # cekilen ya da secilen fotograf (PIL)
        self.foto_sil = False
        ust_bar(self, 0).pack(fill="x", pady=(0, 18))
        etiket(self, "Sürücüyü düzenle" if surucu else "Yeni sürücü", 26, kalin=True).pack(anchor="w")
        etiket(self, "Bilgiler sadece bu bilgisayarda saklanır.", 14, tema.SOLUK).pack(anchor="w", pady=(2, 14))

        govde = ctk.CTkFrame(self, fg_color="transparent")
        govde.pack(fill="both", expand=True)
        govde.grid_columnconfigure(0, weight=3)
        govde.grid_columnconfigure(1, weight=2)

        # Sol: bilgiler
        sol = kart(govde)
        sol.grid(row=0, column=0, sticky="nsew", padx=(0, 10))
        s = self.surucu
        self.ad = self.alan(sol, "Ad soyad", s.get("ad", ""), "Örn. Ahmet Kaya", ilk=True)
        self.yas, self.plaka = self.yan_yana(sol, ("Yaş", str(s.get("yas", "")), "Örn. 34"),
                                             ("Araç plakası", s.get("plaka", ""), "Örn. 34 ABC 123"))
        etiket(sol, "Ehliyet sınıfı", 13, tema.SOLUK).pack(anchor="w", padx=24, pady=(14, 4))
        self.ehliyet = ctk.CTkSegmentedButton(sol, values=EHLIYETLER, font=yazi(13), height=36,
                                              selected_color=tema.SECILI, selected_hover_color=tema.SECILI,
                                              unselected_color=tema.KART_ACIK, text_color=tema.YAZI)
        self.ehliyet.set(self.surucu.get("ehliyet", "B"))
        self.ehliyet.pack(anchor="w", padx=24)

        ctk.CTkFrame(sol, height=1, fg_color=tema.CIZGI).pack(fill="x", padx=24, pady=(22, 0))
        etiket(sol, "Acil durum kişisi", 15, kalin=True).pack(anchor="w", padx=24, pady=(14, 0))
        etiket(sol, "Uyanamazsanız haber verilecek kişi (örn. eşiniz, anneniz, bir arkadaşınız)",
               12, tema.SOLUK).pack(anchor="w", padx=24)
        self.acil_ad, self.acil_tel = self.yan_yana(
            sol, ("Adı", s.get("acil_ad") or "", "Örn. Ayşe Kaya"),
            ("Telefonu", s.get("acil_tel") or "", "Örn. 0532 123 45 67"))

        # Sag: fotograf
        sag = kart(govde)
        sag.grid(row=0, column=1, sticky="nsew", padx=(10, 0))
        etiket(sag, "Profil fotoğrafı", 16, kalin=True).pack(anchor="w", padx=24, pady=(20, 10))
        self.onizleme = tk.Label(sag, bg=tema.KART, bd=0)
        self.onizleme.pack(pady=6)
        self.onizlemeyi_goster()
        satir = ctk.CTkFrame(sag, fg_color="transparent")
        satir.pack(pady=10)
        self.kamera_butonu = buton(satir, "Kamerayı aç", self.kamera_tikla, width=130)
        self.kamera_butonu.pack(side="left", padx=4)
        buton(satir, "Dosyadan seç", self.dosyadan_sec, ana=False, width=120).pack(side="left", padx=4)
        buton(sag, "Fotoğrafı kaldır", self.fotografi_kaldir, ana=False, width=140,
              height=34).pack()

        # Alt butonlar
        alt = ctk.CTkFrame(self, fg_color="transparent")
        alt.pack(fill="x", pady=(16, 0))
        buton(alt, "Kaydet", self.kaydet, width=180).pack(side="right")
        buton(alt, "Vazgeç", lambda: self.uyg.goster("surucu"), ana=False, width=140).pack(side="right", padx=10)

    def alan(self, ust, baslik, deger, ornek, ilk=False, bosluk=24):
        """Basligi ve yazi kutusu olan bir alan. Yazi kutusunu dondurur."""
        etiket(ust, baslik, 13, tema.SOLUK).pack(anchor="w", padx=bosluk, pady=(18 if ilk else 12, 4))
        giris = ctk.CTkEntry(ust, height=40, corner_radius=10, font=yazi(14), fg_color=tema.KART_ACIK,
                             border_color=tema.CIZGI, placeholder_text=ornek)
        if deger:
            giris.insert(0, deger)
        giris.pack(fill="x", padx=bosluk)
        return giris

    def yan_yana(self, ust, sol_alan, sag_alan):
        """Iki alani ayni satira koyar. Iki yazi kutusunu dondurur."""
        satir = ctk.CTkFrame(ust, fg_color="transparent")
        satir.pack(fill="x", padx=24)
        satir.grid_columnconfigure((0, 1), weight=1, uniform="alan")
        kutular = []
        for sutun, (baslik, deger, ornek) in enumerate((sol_alan, sag_alan)):
            yer = ctk.CTkFrame(satir, fg_color="transparent")
            yer.grid(row=0, column=sutun, sticky="ew", padx=(0, 8) if sutun == 0 else (8, 0))
            kutular.append(self.alan(yer, baslik, deger, ornek, bosluk=0))
        return kutular

    # ----- Fotograf -----
    def onizlemeyi_goster(self, resim=None):
        """resim yoksa kayitli fotografi ya da bos daireyi gosterir."""
        if resim is None:
            if self.yeni_foto is not None:
                resim = self.yeni_foto
            elif self.surucu.get("foto") and not self.foto_sil:
                yol = os.path.join(FOTO_KLASORU, self.surucu["foto"])
                resim = Image.open(yol) if os.path.exists(yol) else None
        if resim is None:
            resim = Image.new("RGB", (240, 240), tema.KART_ACIK)
        resim = ImageOps.fit(resim.convert("RGB"), (240, 240))
        self.gorsel = ImageTk.PhotoImage(resim)     # referans tutulmazsa resim kaybolur
        self.onizleme.configure(image=self.gorsel)

    def kamera_tikla(self):
        if self.kamera is None:
            self.kamera = cv2.VideoCapture(self.uyg.kaynak)
            if not self.kamera.isOpened():
                self.kamera = None
                messagebox.showerror("Kamera", "Kamera açılamadı.")
                return
            self.kamera_butonu.configure(text="Fotoğraf çek")
            self.canli()
        else:
            var, kare = self.kamera.read()
            if var:
                self.yeni_foto = self.kareden_resim(kare)
            self.kamerayi_kapat()
            self.onizlemeyi_goster()

    def kareden_resim(self, kare):
        if self.uyg.kaynak == 0:
            kare = cv2.flip(kare, 1)
        return ImageOps.fit(Image.fromarray(cv2.cvtColor(kare, cv2.COLOR_BGR2RGB)), (300, 300))

    def canli(self):
        if self.kamera is None:
            return
        var, kare = self.kamera.read()
        if var:
            self.onizlemeyi_goster(self.kareden_resim(kare))
        self.after(30, self.canli)

    def kamerayi_kapat(self):
        if self.kamera is not None:
            self.kamera.release()
            self.kamera = None
            self.kamera_butonu.configure(text="Kamerayı aç")

    def dosyadan_sec(self):
        yol = filedialog.askopenfilename(filetypes=[("Resim", "*.jpg *.jpeg *.png")])
        if yol:
            self.kamerayi_kapat()
            with Image.open(yol) as dosya:
                self.yeni_foto = ImageOps.fit(dosya.convert("RGB"), (300, 300))
            self.onizlemeyi_goster()

    def fotografi_kaldir(self):
        self.kamerayi_kapat()
        self.yeni_foto, self.foto_sil = None, True
        self.onizlemeyi_goster()

    # ----- Kaydet -----
    def kaydet(self):
        ad = " ".join(self.ad.get().split())
        yas = self.yas.get().strip()
        if not ad:
            messagebox.showwarning("Eksik bilgi", "Ad soyad yazın.")
            return
        if not yas.isdigit() or not 17 <= int(yas) <= 99:
            messagebox.showwarning("Eksik bilgi", "Yaşı 17-99 arasında bir sayı olarak yazın.")
            return

        acil_ad = " ".join(self.acil_ad.get().split())
        acil_tel = " ".join(self.acil_tel.get().split())
        rakamlar = [c for c in acil_tel if c.isdigit()]
        if acil_tel and (len(rakamlar) < 10 or any(c not in "0123456789 +()-" for c in acil_tel)):
            messagebox.showwarning("Telefon", "Telefon numarasını en az 10 rakamla yazın. Örn. 0532 123 45 67")
            return
        if bool(acil_ad) != bool(acil_tel):
            messagebox.showwarning("Acil durum kişisi", "Acil durum kişisinin hem adını hem telefonunu yazın "
                                                        "ya da ikisini de boş bırakın.")
            return

        foto = None if self.foto_sil else self.surucu.get("foto")
        bilgi = {"id": self.surucu.get("id"), "ad": ad, "yas": int(yas), "foto": foto,
                 "plaka": self.plaka.get().strip().upper(), "ehliyet": self.ehliyet.get(),
                 "acil_ad": acil_ad, "acil_tel": acil_tel}
        id = self.uyg.db.surucu_kaydet(bilgi)

        if self.foto_sil and self.surucu.get("foto"):
            eski = os.path.join(FOTO_KLASORU, self.surucu["foto"])
            if os.path.exists(eski):
                os.remove(eski)
        if self.yeni_foto is not None:
            os.makedirs(FOTO_KLASORU, exist_ok=True)
            bilgi["foto"] = f"surucu_{id}.jpg"
            self.yeni_foto.save(os.path.join(FOTO_KLASORU, bilgi["foto"]), quality=90)
            bilgi["id"] = id
            self.uyg.db.surucu_kaydet(bilgi)
        self.uyg.goster("surucu")

    def kapat(self):
        self.kamerayi_kapat()
