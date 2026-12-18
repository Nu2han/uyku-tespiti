# ============================================================
# 2. EKRAN: SAGLIK BILGILERI
# Bir kez girilir, sonraki yolculuklarda hazir gelir.
# ============================================================

import customtkinter as ctk

from risk import RAHATSIZLIKLAR
import tema
from tema import Ekran, avatar, buton, etiket, kart, ust_bar


class SaglikEkrani(Ekran):
    def __init__(self, uygulama):
        super().__init__(uygulama)
        surucu = self.uyg.surucu
        ust_bar(self, 1).pack(fill="x", pady=(0, 18))

        baslik = ctk.CTkFrame(self, fg_color="transparent")
        baslik.pack(fill="x", pady=(0, 14))
        avatar(baslik, surucu, 56).pack(side="left", padx=(0, 14))
        yazi_alani = ctk.CTkFrame(baslik, fg_color="transparent")
        yazi_alani.pack(side="left")
        etiket(yazi_alani, "Sağlık bilgileri", 26, kalin=True).pack(anchor="w")
        etiket(yazi_alani, f"{surucu['ad']} için uykuyu etkileyebilecek durumlar", 14,
               tema.SOLUK).pack(anchor="w")

        k = kart(self)
        k.pack(fill="both", expand=True)
        etiket(k, "Aşağıdakilerden sizde olanları işaretleyin", 16, kalin=True).pack(
            anchor="w", padx=28, pady=(24, 12))

        kayitli = self.uyg.db.rahatsizliklar(surucu["id"])
        self.anahtarlar = {}
        for ad in RAHATSIZLIKLAR:
            satir = ctk.CTkFrame(k, fg_color=tema.KART_ACIK, corner_radius=12, height=56)
            satir.pack(fill="x", padx=28, pady=5)
            satir.pack_propagate(False)
            etiket(satir, ad, 15).pack(side="left", padx=18)
            anahtar = ctk.CTkSwitch(satir, text="", progress_color=tema.VURGU, width=50)
            if ad in kayitli:
                anahtar.select()
            anahtar.pack(side="right", padx=10)
            self.anahtarlar[ad] = anahtar

        etiket(k, "Bu bilgiler sadece bu bilgisayarda saklanır ve yalnızca yol öncesi risk puanında "
                  "kullanılır.\nTıbbi bir değerlendirme değildir.", 13, tema.SOLUK,
               justify="left").pack(anchor="w", padx=28, pady=(16, 20))

        alt = ctk.CTkFrame(self, fg_color="transparent")
        alt.pack(fill="x", pady=(16, 0))
        buton(alt, "Kaydet ve devam  →", self.devam, width=200).pack(side="right")
        buton(alt, "←  Geri", lambda: self.uyg.goster("surucu"), ana=False,
              width=120).pack(side="right", padx=10)

    def devam(self):
        secili = [ad for ad, anahtar in self.anahtarlar.items() if anahtar.get()]
        self.uyg.db.rahatsizlik_kaydet(self.uyg.surucu["id"], secili)
        self.uyg.goster("yolculuk")
