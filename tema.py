import os
import time
from tkinter import messagebox

import customtkinter as ctk
from PIL import Image, ImageDraw, ImageFont, ImageOps

from veritabani import FOTO_KLASORU

TEMALAR = {
    "gunduz": {"ARKA": "#e6f2eb", "KART": "#ffffff", "KART_ACIK": "#eef6f1", "CIZGI": "#d3e5da",
               "YAZI": "#1c3a2f", "SOLUK": "#6c887d", "VURGU": "#2f8f6b", "VURGU_HOVER": "#26795a",
               "SECILI": "#c6e7d6", "SARI": "#c98a12", "KIRMIZI": "#d9473a",
               "UYARI_ARKA": "#fdf0d5", "UYARI_YAZI": "#8a5a00"},
    "gece":   {"ARKA": "#0d1716", "KART": "#15211f", "KART_ACIK": "#1c2b28", "CIZGI": "#2a3d39",
               "YAZI": "#e9f1ef", "SOLUK": "#8ca5a0", "VURGU": "#2c9f7b", "VURGU_HOVER": "#248566",
               "SECILI": "#1f4d40", "SARI": "#e3a72b", "KIRMIZI": "#e5533f",
               "UYARI_ARKA": "#3a3216", "UYARI_YAZI": "#f2c14e"},
}
BEYAZ = "#ffffff"
TEMA = None
ARKA = KART = KART_ACIK = CIZGI = YAZI = SOLUK = VURGU = VURGU_HOVER = SECILI = None
SARI = KIRMIZI = UYARI_ARKA = UYARI_YAZI = None
GECE_BASLANGIC, GECE_BITIS = 19, 7


def tema_sec(ad):
    global TEMA
    TEMA = ad
    globals().update(TEMALAR[ad])
    ctk.set_appearance_mode("light" if ad == "gunduz" else "dark")


saat = time.localtime().tm_hour
tema_sec("gece" if saat >= GECE_BASLANGIC or saat < GECE_BITIS else "gunduz")

FONT = "Segoe UI"


def yazi(boyut, kalin=False):
    return ctk.CTkFont(family=FONT, size=boyut, weight="bold" if kalin else "normal")


def kart(ust, **ayar):
    return ctk.CTkFrame(ust, fg_color=KART, corner_radius=16, **ayar)


def etiket(ust, metin, boyut=13, renk=None, kalin=False, **ayar):
    return ctk.CTkLabel(ust, text=metin, font=yazi(boyut, kalin), text_color=renk or YAZI, **ayar)


def buton(ust, metin, komut, ana=True, **ayar):
    renkler = ({"fg_color": VURGU, "hover_color": VURGU_HOVER, "text_color": BEYAZ} if ana else
               {"fg_color": KART_ACIK, "hover_color": CIZGI, "text_color": YAZI})
    ayar = {"height": 42, "corner_radius": 12, "font": yazi(14, True), **renkler, **ayar}
    return ctk.CTkButton(ust, text=metin, command=komut, **ayar)


def bas_harfler(ad):
    parcalar = ad.split()
    return "".join(p[0] for p in parcalar[:2]).upper() if parcalar else "?"


def avatar(ust, surucu, boyut=72):
    b = boyut * 2
    yol = os.path.join(FOTO_KLASORU, surucu["foto"]) if surucu.get("foto") else ""
    if os.path.exists(yol):
        with Image.open(yol) as dosya:
            resim = ImageOps.fit(dosya.convert("RGB"), (b, b))
    else:
        resim = Image.new("RGB", (b, b), VURGU)
        ciz = ImageDraw.Draw(resim)
        ciz.text((b / 2, b / 2), bas_harfler(surucu["ad"]), fill=BEYAZ,
                 font=kalin_yazi_tipi(b // 3), anchor="mm")
    maske = Image.new("L", (b, b), 0)
    ImageDraw.Draw(maske).ellipse((0, 0, b, b), fill=255)
    resim.putalpha(maske)
    gorsel = ctk.CTkImage(resim, resim, size=(boyut, boyut))
    return ctk.CTkLabel(ust, text="", image=gorsel)


def kalin_yazi_tipi(boyut):
    for ad in ("segoeuib.ttf", "arialbd.ttf", "DejaVuSans-Bold.ttf"):
        try:
            return ImageFont.truetype(ad, boyut)
        except OSError:
            pass
    return ImageFont.load_default(boyut)


ADIMLAR = ["Sürücü", "Sağlık", "Yol öncesi", "Takip"]
HEDEFLER = ["surucu", "saglik", "yolculuk", None]


def ust_bar(ekran, adim):
    bar = ctk.CTkFrame(ekran, fg_color="transparent")
    etiket(bar, "Sürücü Uyku Takip Sistemi", 18, kalin=True).pack(side="left")
    uyg = ekran.uyg
    mod_dugmesi(bar, uyg).pack(side="right", padx=(12, 0))
    for i in range(len(ADIMLAR) - 1, -1, -1):
        aktif = i == adim
        acik = HEDEFLER[i] is not None and (i == 0 or uyg.surucu is not None) and not aktif
        ctk.CTkButton(bar, text=f"{i + 1}  {ADIMLAR[i]}", font=yazi(12, aktif), width=110, height=30,
                      corner_radius=14, fg_color=VURGU if aktif else KART,
                      hover_color=CIZGI if acik else (VURGU if aktif else KART),
                      text_color=BEYAZ if aktif else YAZI if acik else CIZGI,
                      command=lambda i=i, acik=acik: adima_git(uyg, i, acik, aktif=(i == adim)),
                      cursor="hand2").pack(side="right", padx=4)
    return bar


def mod_dugmesi(ust, uyg):
    metin = "☾  Gece modu" if TEMA == "gunduz" else "☀  Gündüz modu"
    return ctk.CTkButton(ust, text=metin, width=130, height=30, corner_radius=14, font=yazi(12, True),
                         fg_color=KART_ACIK, hover_color=CIZGI, text_color=YAZI,
                         command=uyg.tema_degistir)


def adima_git(uyg, i, acik, aktif):
    if aktif:
        return
    if acik:
        uyg.goster(HEDEFLER[i])
    elif i == 3:
        messagebox.showinfo("Takip", "Takip, Yol öncesi ekranındaki \"Takibi başlat\" düğmesiyle açılır.")
    else:
        messagebox.showinfo(ADIMLAR[i], "Önce bir sürücü kartındaki \"Seç\" düğmesine basın.")


class Ekran(ctk.CTkFrame):

    def __init__(self, uygulama):
        super().__init__(uygulama, fg_color="transparent")
        self.uyg = uygulama

    def kapat(self):
        pass
