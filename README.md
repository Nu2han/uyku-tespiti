# Sürücü Uyku ve Yorgunluk Takip Sistemi

Kameradan sürücünün uyuyup uyumadığını ve ne kadar yorgun olduğunu anlayan görüntü işleme projesi. Python, OpenCV, MediaPipe ve CustomTkinter ile yazıldı.

## Farkı ne?

- **Uyanma testi:** Alarm, göz açılınca susmaz. Sürücü rastgele verilen bir görevi (3 kez göz kırp, ağzını aç, başını yana eğ) yaparak uyandığını kanıtlar. Tepki süresi de ölçülür.
- **Yol öncesi risk puanı:** Uyku saati, çıkış saati, yolculuk süresi, yol tipi (şehir içi, otoyol, dağ / köy yolu), sürücünün hissi ve sağlık durumuna göre 0-100 arası puan verilir. Risk yükseldikçe takip daha hassas çalışır.
- **Sürücü değiştirme önerisi:** Yorgunluk yüksekse program başka bir sürücüye geçilmesini önerir.
- **Acil durum:** Alarm en yüksek seviyede 15 saniye çalmasına rağmen sürücü uyanmazsa ekran kırmızıya döner ve 10 saniyelik geri sayım başlar. Sürücü "İyiyim" demezse acil durum kişisinin bilgileri gösterilir. (Simülasyon: program gerçek arama yapmaz.)

## Ekranlar

1. **Sürücü seçimi:** Fotoğraflı sürücü kartları, acil durum kişisi, ekleme, düzenleme ve son yolculuk özeti
2. **Sağlık bilgileri:** Uykuyu etkileyebilecek durumlar
3. **Yola çıkmadan önce:** Beş soru, tahmini varış saati, canlı hesaplanan risk puanı ve puanın nedenleri
4. **Canlı takip:** Kamera, yorgunluk skoru, göz açıklığı grafiği, alarm ve uyanma testi

Gündüz ve gece modu vardır. Açılışta saate göre seçilir, düğmeyle değiştirilir.

| Risk | Alarm kaç saniyede çalar | Mola hatırlatması |
|---|---|---|
| Düşük (0-29) | 1,5 sn | 2 saatte bir |
| Orta (30-59) | 1,2 sn | 1 saatte bir |
| Yüksek (60-100) | 1,0 sn | 30 dakikada bir |

## Kurulum ve çalıştırma

Python 3.9-3.12 gerekir. Alarm sesi yalnızca Windows'ta çalışır.

```
pip install -r requirements.txt
python app.py
```

Video dosyasıyla denemek için: `python app.py video.mp4`

Takip ekranında: `k` kalibrasyon, `i` görüntü iyileştirme, `t` uyanma testi, `boşluk` acil durumda "İyiyim".

Kalibrasyon, göz eşiğini kişiye göre ayarlar: `k` tuşuna basıp gözler açık beklenir, 1. bipte gözler kapatılır, 2. bipte açılır. Yapılmazsa varsayılan eşik (0,18) kullanılır.

Takip bitince `kayitlar/` klasörüne olay listesi (CSV) ve grafikli oturum raporu (PNG) kaydedilir.

Arayüzsüz, tek pencerelik sürüm de çalışır: `python uyku_tespiti_pro.py`

## Nasıl çalışıyor?

1. **Görüntü iyileştirme:** Parlaklık kanalına CLAHE uygulanır. Ortam karanlıksa önce gama düzeltme ve medyan filtre kullanılır.
2. **Yüz noktaları:** MediaPipe Face Mesh'in hazır modeli göz, ağız, alın ve çene noktalarını bulur.
3. **Ölçüm:** Göz için EAR (yükseklik / genişlik), ağız için açıklık oranı, baş için eğim açısı hesaplanır.
4. **Karar:** Göz belirlenen süre kapalı kalırsa uyku, baş 2 saniye 22 dereceden fazla saparsa baş düşmesi sayılır.
5. **Yorgunluk puanı:** Son 60 saniyede gözün kapalı kaldığı süreye (PERCLOS) bakılır. Esneme, uyku, baş düşmesi ve yavaş tepki puan ekler.

Ekrandaki gri, eşikleme ve morfoloji görüntüleri göz bölgesindeki adımları gösterir, uyku kararını etkilemez. Puan ağırlıkları bu proje için belirlenmiş basit kurallardır.

## Dosyalar

| Dosya | İçerik |
|---|---|
| `app.py` | Programı başlatır, ekranlar arasında geçiş yapar |
| `uyku_tespiti_pro.py` | Tespit hesapları (EAR, karar, yorgunluk, rapor) ve arayüzsüz sürüm |
| `motor.py` | Her kamera karesini sırayla hesaplardan geçirir |
| `alarm.py` | 10 seviyeli yükselen alarm |
| `uyanma_testi.py` | Uyanma testi |
| `acil_durum.py` | Acil durum geri sayımı ve bildirimi |
| `risk.py` | Yol öncesi risk puanı |
| `veritabani.py` | Sürücü ve yolculuk kayıtları (SQLite) |
| `tema.py` | Renkler, gündüz ve gece modu |
| `ekran_*.py` | Arayüz ekranları |
| `uyku_tespiti.py` | İlk sürüm |

## Gizlilik ve sınırlar

Sürücü bilgileri, acil durum kişileri, sağlık bilgileri, fotoğraflar ve oturum raporları sadece bilgisayarda (`surucular.db`, `profiller/`, `kayitlar/`) saklanır ve GitHub'a yüklenmez.

Tıbbi bir cihaz değildir. Koyu gözlük, çok düşük ışık ve yüzün kameradan uzaklaşması sonucu bozabilir.
