# Earthquake Analytics Dashboard

> Bu depodaki ikinci araç olan **Kentsel Dönüşüm Karar Destek Aracı** (parselden maliyet ve kâr hesabı, 3B gösterim) [`claude/urban-transformation-support-fqlgt0` dalında](https://github.com/aaasiroglu/earthquake-analytics/tree/claude/urban-transformation-support-fqlgt0/urban-transformation).

Bilimsel ve hobi amaçlı herkes için, USGS ve AFAD kaynaklı güncel ve geçmiş depremleri harita üzerinde, şehir seçerek ve zamana göre interaktif olarak analiz edebileceğiniz web uygulaması.

## Özellikler
- Global ve Türkiye depremleri (AFAD & USGS)
- Harita üzerinde şehir/bölge seçimi
- Zamana göre slider (en eski > en yeni)
- Büyüklük filtresi
- Kaynak karşılaştırması
- Anlık veri çekme (cache yok)
- PowerBI gibi BI araçları için JSON API (hazır)
- Tamamen açık kaynak & Python tabanlı

## Kurulum
1. Gerekli kütüphaneleri kurun:
    pip install -r requirements.txt

2. Backend API (FastAPI) başlat:
    cd backend
    uvicorn main:app --reload
    # API http://localhost:8000 adresinde çalışacak

3. Dashboard (Dash) başlat:
    cd ../dashboard
    python app.py
    # Dashboard http://localhost:8050 adresinde çalışacak

## API

`GET /earthquakes?source=all|usgs|afad&start=2026-12-01&end=2026-12-30&minmag=3`

- Tarih verilmezse son 30 gün. Saatsiz bitiş tarihi o günün tamamını kapsar.
- Bir kaynak yanıt vermezse diğerinin verisi döner ve `X-Failed-Sources` başlığı eksik kaynağı söyler. Hiçbiri yanıt vermezse 502.
- `GET /health` yalnızca servisin ayakta olduğunu söyler.

## Test

    pip install -r requirements.txt pytest httpx
    python -m pytest

Testler ağa çıkmaz, kaynakların yanıtını taklit eder.

## Bilinen sınırlar

- `source=all` aynı depremi iki kaynaktan ayrı ayrı verebilir; eşleştirme yapılmaz. Sayım için tek kaynak seçin.
- AFAD tarih alanının saat dilimi doğrulanmadı ve çevrilmeden aktarılır; USGS zamanları UTC'dir.
- AFAD isteği belgelenen parametrelerle yazıldı, ancak canlı serviste henüz denenmedi.
- Uyarı ya da acil durum kararı için kullanılmaz.

## Geliştirme ve Özelleştirme
- Dilerseniz yeni kaynaklar ekleyin (örn. EMSC).
- Arayüze yeni filtreler, harita stilleri veya animasyonlar ekleyin.
- PowerBI veya diğer BI araçlarına veri sunmak için backend'i kullanabilirsiniz.

