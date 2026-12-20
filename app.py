import sys

import customtkinter as ctk
import mediapipe as mp

from ekran_saglik import SaglikEkrani
from ekran_surucu import SurucuEkrani, SurucuFormu
from ekran_takip import TakipEkrani
from ekran_yolculuk import YolculukEkrani
import tema
from veritabani import Veritabani

EKRANLAR = {"surucu": SurucuEkrani, "form": SurucuFormu, "saglik": SaglikEkrani,
            "yolculuk": YolculukEkrani, "takip": TakipEkrani}


class Uygulama(ctk.CTk):
    def __init__(self, kaynak):
        super().__init__(fg_color=tema.ARKA)
        self.title("Sürücü Uyku Takip Sistemi")
        self.geometry("1320x800")
        self.minsize(1200, 740)
        self.kaynak = kaynak           
        self.db = Veritabani()
        self.surucu = None             
        self.yolculuk = None            
        self.ekran = None
        self.son = None                 
        self.protocol("WM_DELETE_WINDOW", self.kapat)
        self.goster("surucu")

    def goster(self, ad, **ayar):

        if self.ekran is not None:
            self.ekran.kapat()
            self.ekran.destroy()
        self.son = (ad, ayar)
        self.ekran = EKRANLAR[ad](self, **ayar)
        self.ekran.pack(fill="both", expand=True, padx=26, pady=20)

    def tema_degistir(self):

        tema.tema_sec("gece" if tema.TEMA == "gunduz" else "gunduz")
        self.configure(fg_color=tema.ARKA)
        ad, ayar = self.son
        if ad == "takip":
            ayar = {"devir": self.ekran.devret()}
        self.goster(ad, **ayar)

    def kapat(self):
        if self.ekran is not None:
            self.ekran.kapat()          
        self.destroy()


if __name__ == "__main__":
    if not hasattr(mp, "solutions"):
        print("Bu MediaPipe surumu uygun degil. Python 3.9-3.12 ile sunu calistir:")
        print("  pip install -r requirements.txt")
        sys.exit()
    Uygulama(sys.argv[1] if len(sys.argv) > 1 else 0).mainloop()
