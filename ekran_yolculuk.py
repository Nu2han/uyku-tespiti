import time

import customtkinter as ctk

from risk import HISLER, SURE_ARALIGI, SURELER, YOLLAR, risk_hesapla, saat_yazisi
import tema
from tema import Ekran, buton, etiket, kart, ust_bar, yazi


def seviye_rengi(seviye):
    return {"DÜŞÜK": tema.VURGU, "ORTA": tema.SARI, "YÜKSEK": tema.KIRMIZI}[seviye]


class YolculukEkrani(Ekran):
    def __init__(self, uygulama):
        super().__init__(uygulama)
        ust_bar(self, 2).pack(fill="x", pady=(0, 18))
        etiket(self, "Yola çıkmadan önce", 26, kalin=True).pack(anchor="w")
        etiket(self, f"{self.uyg.surucu['ad']}, birkaç soruyu cevaplayın.", 14,
               tema.SOLUK).pack(anchor="w", pady=(2, 14))

        govde = ctk.CTkFrame(self, fg_color="transparent")
        govde.pack(fill="both", expand=True)
        govde.grid_columnconfigure(0, weight=3)
        govde.grid_columnconfigure(1, weight=2)
        govde.grid_rowconfigure(0, weight=1)

        sol = kart(govde)
        sol.grid(row=0, column=0, sticky="nsew", padx=(0, 10))

        self.soru(sol, "Son 24 saatte kaç saat uyudunuz?")
        satir = ctk.CTkFrame(sol, fg_color="transparent")
        satir.pack(fill="x", padx=28)
        self.uyku = ctk.CTkSlider(satir, from_=0, to=12, number_of_steps=24, command=self.hesapla,
                                  progress_color=tema.VURGU, button_color=tema.VURGU, button_hover_color=tema.VURGU)
        self.uyku.set(7)
        self.uyku.pack(side="left", fill="x", expand=True)
        self.uyku_yazisi = etiket(satir, "", 20, kalin=True, width=90)
        self.uyku_yazisi.pack(side="right")

        self.soru(sol, "Saat kaçta yola çıkacaksınız?")
        satir = ctk.CTkFrame(sol, fg_color="transparent")
        satir.pack(fill="x", padx=28)
        self.cikis = ctk.CTkSlider(satir, from_=0, to=23.5, number_of_steps=47, command=self.hesapla,
                                   progress_color=tema.VURGU, button_color=tema.VURGU, button_hover_color=tema.VURGU)
        simdi = time.localtime()
        yarim_saat = -(-(simdi.tm_hour * 60 + simdi.tm_min) // 30) / 2
        self.cikis.set(yarim_saat % 24)
        self.cikis.pack(side="left", fill="x", expand=True)
        self.cikis_yazisi = etiket(satir, "", 20, kalin=True, width=90)
        self.cikis_yazisi.pack(side="right")

        self.soru(sol, "Yolculuk ne kadar sürecek?")
        self.sure = self.secenekler(sol, list(SURELER), "1-3 saat")

        self.soru(sol, "Nerede araç kullanacaksınız?")
        self.yol = self.secenekler(sol, list(YOLLAR), "Şehir içi")

        self.soru(sol, "Kendinizi nasıl hissediyorsunuz?")
        self.his = self.secenekler(sol, HISLER, "Normal")

        self.varis = etiket(sol, "", 13, tema.SOLUK)
        self.varis.pack(anchor="w", padx=28, pady=(18, 0))

        sag = kart(govde)
        sag.grid(row=0, column=1, sticky="nsew", padx=(10, 0))
        etiket(sag, "Yol öncesi risk", 16, tema.SOLUK).pack(anchor="w", padx=28, pady=(24, 0))
        self.puan = etiket(sag, "", 64, kalin=True)
        self.puan.pack(anchor="w", padx=26)
        self.cubuk = ctk.CTkProgressBar(sag, height=10, corner_radius=5, fg_color=tema.KART_ACIK)
        self.cubuk.pack(fill="x", padx=28, pady=(0, 10))
        self.seviye = etiket(sag, "", 20, kalin=True)
        self.seviye.pack(anchor="w", padx=28)
        self.nedenler = ctk.CTkFrame(sag, fg_color="transparent")
        self.nedenler.pack(fill="x", padx=28, pady=(14, 0))
        self.ayar = ctk.CTkFrame(sag, fg_color=tema.KART_ACIK, corner_radius=12)
        self.ayar.pack(fill="x", padx=28, pady=(16, 0))
        self.ayar_yazisi = etiket(self.ayar, "", 13, justify="left")
        self.ayar_yazisi.pack(anchor="w", padx=16, pady=12)
        self.uyari = etiket(sag, "", 14, tema.KIRMIZI, kalin=True, justify="left", wraplength=360)
        self.uyari.pack(anchor="w", padx=28, pady=(14, 0))

        alt = ctk.CTkFrame(self, fg_color="transparent")
        alt.pack(fill="x", pady=(16, 0))
        self.baslat = buton(alt, "Takibi başlat  ▶", self.devam, width=200)
        self.baslat.pack(side="right")
        buton(alt, "←  Geri", lambda: self.uyg.goster("saglik"), ana=False,
              width=120).pack(side="right", padx=10)
        self.hesapla()

    def soru(self, ust, metin):
        etiket(ust, metin, 16, kalin=True).pack(anchor="w", padx=28, pady=(18, 8))

    def secenekler(self, ust, degerler, secili):
        dugme = ctk.CTkSegmentedButton(ust, values=degerler, command=self.hesapla, height=40,
                                       font=yazi(13), selected_color=tema.SECILI,
                                       selected_hover_color=tema.SECILI, unselected_color=tema.KART_ACIK,
                                       text_color=tema.YAZI)
        dugme.set(secili)
        dugme.pack(fill="x", padx=28)
        return dugme

    def hesapla(self, _=None):
        uyku = self.uyku.get()
        self.uyku_yazisi.configure(text=f"{uyku:g} saat")
        cikis = self.cikis.get()
        self.cikis_yazisi.configure(text=saat_yazisi(cikis))
        en_az, en_cok = SURE_ARALIGI[self.sure.get()]
        self.varis.configure(text=f"Tahmini varış: {saat_yazisi(cikis + en_az)} - {saat_yazisi(cikis + en_cok)} arası")

        rahatsizliklar = self.uyg.db.rahatsizliklar(self.uyg.surucu["id"])
        self.risk = risk_hesapla(uyku, self.sure.get(), self.his.get(), rahatsizliklar, cikis, self.yol.get())
        self.risk["uyku_saati"] = uyku

        renk = seviye_rengi(self.risk["seviye"])
        self.puan.configure(text=f"%{self.risk['puan']}", text_color=renk)
        self.cubuk.configure(progress_color=renk)
        self.cubuk.set(self.risk["puan"] / 100)
        self.seviye.configure(text=f"{self.risk['seviye'].capitalize()} risk", text_color=renk)

        for eski in self.nedenler.winfo_children():
            eski.destroy()
        if not self.risk["nedenler"]:
            etiket(self.nedenler, "Riski artıran bir durum yok.", 14, tema.SOLUK).pack(anchor="w")
        for puan, neden in self.risk["nedenler"]:
            etiket(self.nedenler, f"+{puan}   {neden}", 14, tema.YAZI).pack(anchor="w", pady=1)

        mola = self.risk["mola_dk"]
        mola = f"{mola // 60} saatte" if mola >= 60 else f"{mola} dakikada"
        self.ayar_yazisi.configure(
            text=f"Takip ayarı\nGöz {self.risk['uyku_suresi']:g} sn kapalı kalınca alarm çalar  ·  "
                 f"{mola} bir mola hatırlatılır".replace(".", ","))
        self.uyari.configure(text="Yola çıkmanız önerilmez. Önce dinlenin ya da başka bir sürücü "
                                  "seçin." if self.risk["seviye"] == "YÜKSEK" else "")
        self.baslat.configure(text="Yine de başlat  ▶" if self.risk["seviye"] == "YÜKSEK"
                              else "Takibi başlat  ▶")

    def devam(self):
        self.uyg.yolculuk = self.risk
        self.uyg.goster("takip")
