# ============================================================
# VERITABANI (SQLite)
# Suruculer ve yolculuklar bu klasordeki surucular.db dosyasinda tutulur.
# Saglik bilgisi icerdigi icin bu dosya GitHub'a yuklenmez (.gitignore).
# ============================================================

import os
import sqlite3
import time

KLASOR = os.path.dirname(os.path.abspath(__file__))
DOSYA = os.path.join(KLASOR, "surucular.db")
FOTO_KLASORU = os.path.join(KLASOR, "profiller")


class Veritabani:
    def __init__(self, dosya=DOSYA):
        self.db = sqlite3.connect(dosya)
        self.db.row_factory = sqlite3.Row      # satirlara isimle erisilir: satir["ad"]
        self.db.executescript("""
            CREATE TABLE IF NOT EXISTS surucu (
                id INTEGER PRIMARY KEY,
                ad TEXT NOT NULL,
                yas INTEGER,
                plaka TEXT,
                ehliyet TEXT,
                foto TEXT,
                rahatsizlik TEXT DEFAULT '',
                acil_ad TEXT DEFAULT '',
                acil_tel TEXT DEFAULT ''
            );
            CREATE TABLE IF NOT EXISTS yolculuk (
                id INTEGER PRIMARY KEY,
                surucu_id INTEGER,
                tarih TEXT,
                sure_sn REAL,
                uyku_saati REAL,
                risk INTEGER,
                en_yuksek INTEGER,
                uyku INTEGER,
                bas_dusmesi INTEGER,
                esneme INTEGER,
                ort_tepki REAL
            );
        """)

        # Eski surumde olusturulan dosyada acil durum sutunlari yoksa eklenir
        sutunlar = [s["name"] for s in self.db.execute("PRAGMA table_info(surucu)")]
        for sutun in ("acil_ad", "acil_tel"):
            if sutun not in sutunlar:
                self.db.execute(f"ALTER TABLE surucu ADD COLUMN {sutun} TEXT DEFAULT ''")
        self.db.commit()

    # ---------- Suruculer ----------
    def suruculer(self):
        return [dict(s) for s in self.db.execute("SELECT * FROM surucu ORDER BY ad")]

    def surucu(self, id):
        satir = self.db.execute("SELECT * FROM surucu WHERE id = ?", (id,)).fetchone()
        return dict(satir) if satir else None

    def surucu_kaydet(self, bilgi):
        """bilgi'de id varsa gunceller, yoksa yeni surucu ekler. id'yi dondurur."""
        alanlar = (bilgi["ad"], bilgi["yas"], bilgi["plaka"], bilgi["ehliyet"], bilgi.get("foto"),
                   bilgi.get("acil_ad", ""), bilgi.get("acil_tel", ""))
        if bilgi.get("id"):
            self.db.execute("UPDATE surucu SET ad=?, yas=?, plaka=?, ehliyet=?, foto=?, "
                            "acil_ad=?, acil_tel=? WHERE id=?",
                            (*alanlar, bilgi["id"]))
            id = bilgi["id"]
        else:
            id = self.db.execute("INSERT INTO surucu (ad, yas, plaka, ehliyet, foto, acil_ad, acil_tel) "
                                 "VALUES (?,?,?,?,?,?,?)",
                                 alanlar).lastrowid
        self.db.commit()
        return id

    def surucu_sil(self, id):
        surucu = self.surucu(id)
        if surucu and surucu["foto"] and os.path.exists(surucu["foto"]):
            os.remove(surucu["foto"])
        self.db.execute("DELETE FROM yolculuk WHERE surucu_id = ?", (id,))
        self.db.execute("DELETE FROM surucu WHERE id = ?", (id,))
        self.db.commit()

    def rahatsizliklar(self, id):
        metin = self.surucu(id)["rahatsizlik"] or ""
        return [r for r in metin.split(";") if r]

    def rahatsizlik_kaydet(self, id, liste):
        self.db.execute("UPDATE surucu SET rahatsizlik = ? WHERE id = ?", (";".join(liste), id))
        self.db.commit()

    # ---------- Yolculuklar ----------
    def yolculuk_kaydet(self, surucu_id, ozet):
        self.db.execute("""INSERT INTO yolculuk (surucu_id, tarih, sure_sn, uyku_saati, risk,
                           en_yuksek, uyku, bas_dusmesi, esneme, ort_tepki)
                           VALUES (?,?,?,?,?,?,?,?,?,?)""",
                        (surucu_id, time.strftime("%d.%m.%Y %H:%M"), ozet["sure_sn"],
                         ozet["uyku_saati"], ozet["risk"], ozet["en_yuksek"], ozet["uyku"],
                         ozet["bas_dusmesi"], ozet["esneme"], ozet["ort_tepki"]))
        self.db.commit()

    def son_yolculuk(self, surucu_id):
        satir = self.db.execute("SELECT * FROM yolculuk WHERE surucu_id = ? ORDER BY id DESC LIMIT 1",
                                (surucu_id,)).fetchone()
        return dict(satir) if satir else None
