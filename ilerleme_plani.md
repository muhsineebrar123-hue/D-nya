# Ilerleme Plani

Tarih: 2026-02-16
Durum: Guncel. A1 ERA5 gercek CDS fetch ve C1 normalize pipeline ilk versiyonu eklendi.

## 1) Stratejik hedef (tek cümle)
Ikilim-biyoceşitlilik-goc geri beslemelerini 3B dunya uzerinde counterfactual (karsi-olgusal) senaryo dagilimlariyla calistiran, belirsizlik ve nedensellik izini birincil cikti yapan karar destek platformunu uretime hazir hale getirmek.

## 2) Mevcut durum ozeti (as-is)
- Backend FastAPI ayakta, Docker ile calisiyor.
- Simulasyon cekirdegi var: tek kosu, timeline, compare, counterfactual, data-gap.
- Veri ingest var: GBIF + WorldCover gercek fetch, ERA5 kimlik bilgisi kontrol/placeholder.
- Provenance ve manifest yazimi var (`data/raw/<run_id>/`).
- Frontend prototip var (Cesium tabanli).
- Kalici oturum disiplini var (`AGENTS.md`, `PROJECT_NOTES.md`).

## 3) Nihai hedef resmi (to-be)
- Kaynaklardan veriyi duzenli al, normalize et, tek grid uzerinde birlestir.
- Simulasyon ciktisini mekansal/zamansal olarak aciklanabilir sekilde sun.
- Belirsizlikten veri toplama gorevleri uret.
- Mudahale portfoyu ve maliyet-etki optimizasyonu sun.
- Docker/CI ile tekrar-uretilebilir dagitim sagla.

## 4) Fazlara gore detayli yol haritasi

### Faz A - Veri katmani guclendirme (once)
Amac: Ingest edilen ham veriyi tek semada toplayip simulasyon girdisine donusturmek.

A1) ERA5 tam entegrasyon
- `cdsapi` istemcisi ekle.
- Kimlik bilgisi akisi:
  - `CDSAPI_URL`
  - `CDSAPI_KEY`
- Dataset:
  - `reanalysis-era5-single-levels`
  - degiskenler: `2m_temperature`, `total_precipitation`, `10m_u_component_of_wind`, `10m_v_component_of_wind` (ilk asama)
- Is akisi:
  - istek olusturma
  - indirme
  - netCDF/GRIB parse
  - zaman penceresi ortalama/ozet
- Basari kriteri:
  - ERA5 "skipped" yerine "ok" donecek.
  - `era5.json` ve `era5.provenance.json` olusacak.

A2) WorldCover normalize adimi
- STAC item varliklarini ortak hucreleme semasina map et.
- Arazi ortusu siniflarini platform siniflarina esle:
  - forest
  - cropland
  - urban
  - wetland
  - bare
  - water
- Basari kriteri:
  - `normalized_worldcover.parquet` (veya jsonl) uretilsin.

A3) GBIF kalite filtresi
- Koordinat supheli kayit eleme.
- Taksonomik seviye standardizasyonu (species/genus fallback).
- Duplikasyon temizligi.
- Basari kriteri:
  - kalite raporu dosyasi (`gbif_quality_report.json`) olussun.

A4) Ortak grid donusumu
- Grid tanimi:
  - global kaba grid (MVP)
  - kritik bolgeler icin ileride adaptif alt-grid
- Her kaynagi grid hucrelerine aggregate et.
- Basari kriteri:
  - tek dosyada `cell_id` tabanli birlesik girdi.

### Faz B - Simulasyon cekirdegi bilimsel derinlik
Amac: Basit oyunca modelden savunulabilir model davranisina gecmek.

B1) Mudahale semasi genisletme
- Mudahale tipleri:
  - quarantine
  - restoration
  - corridor_open/close
  - bio_control
- Her mudahale icin:
  - gecikme
  - sure
  - yan etki
  - maliyet katsayisi
- Basari kriteri:
  - API modeli + motor davranisi + testler birlikte guncellenmis olmalı.

B2) Ekolojik ag (hafif ama dinamik)
- Trophic bag matrisi (av-avci/rekabet).
- Hucre bazli basit gecis denklemi.
- Basari kriteri:
  - en az 2 senaryo tipinde ag etkisi metriklere yansisin.

B3) Belirsizlik motoru iyilestirme
- Monte Carlo sadece seed degil:
  - parametre dagilimi
  - veri kalitesi agirligi
- Cikti:
  - p10/p50/p90
  - hucre-bazli belirsizlik skoru
- Basari kriteri:
  - `compare` ve `data-gaps` endpointleri yeni belirsizlik metriklerini kullansin.

### Faz C - Veri->simulasyon baglama
Amac: Gercek veriyle model kosusu.

C1) Preprocess pipeline script
- `scripts/build_features.ps1` veya Python CLI.
- Giris: `data/raw/<run_id>/...`
- Cikis: `data/processed/<run_id>/features.*`
- Basari kriteri:
  - Tek komutla hamdan ozellik cikarma.

C2) Engine input override
- Simulasyon motoru random initialize yerine opsiyonel `features` ile initialize etsin.
- Basari kriteri:
  - Ayni run_id ile tekrar kosuda ayni baslangic durumu.

### Faz D - Frontend guclendirme
Amac: Gercek kullanim hissi ve karar destek gorunumu.

D1) Katman yonetimi
- Habitat, biodiversity, human pressure, uncertainty toggle.
- Opacity kontrol.

D2) Timeline karsilastirma
- A/B senaryo fark haritasi.
- Adim bazli slider + oynat/durdur.

D3) Nedensellik izi paneli
- Hucre secilince:
  - etkilenen mekanizma
  - tetikleyen mudahale
  - veri kaynagi guveni

D4) Belirsizlik paneli
- "Nerede emin degilim?" haritasi.
- Data-gap endpoint ciktisini gorev listesi olarak goster.

### Faz E - Operasyonellestirme (Docker + kalite)
Amac: Tekrar edilebilirlik ve ekip calismasi.

E1) Docker iyilestirme
- API image katman optimizasyonu.
- `docker compose` profilleri (dev/prod).

E2) Test katmani
- Unit test:
  - connector parserlari
  - simulation transition kurallari
- API test:
  - endpoint schema
  - status code
  - ornek payload
- Basari kriteri:
  - minimum test coverage hedefi: %70 (ilk hedef).

E3) CI akisi
- GitHub Actions:
  - lint
  - test
  - docker build smoke
- Basari kriteri:
  - main branch'e bozuk build merge olmasin.

### Faz F - Bilimsel ve etik katman
Amac: Karar destek iddiasini guclendirmek.

F1) Lisans/provenance guvencesi
- Her dataset icin lisans ve atif metni zorunlu alan.
- Cikti raporuna otomatik kaynak bolumu.

F2) Sosyal etki/yanlilik kontrolu
- Goc-kirilganlik modelinde varsayim gunlugu.
- "Model limitleri" raporu.

F3) Aciklanabilirlik raporu
- Senaryo sonucunda:
  - en etkili 5 faktor
  - en belirsiz 5 faktor
  - onerilen veri toplama aksiyonlari

## 5) Teknik gorev backlog'u (is parcaciklari)

P0 - Hemen sonraki oturum
- [x] ERA5 CDS gercek fetch implementasyonu.
- [x] Ingest sonucu normalize pipeline ilk versiyon.
- [x] `data/processed` klasor yapisi.
- [ ] Engine input override ile `features` enjeksiyonu (bir sonraki P0).

P1
- [x] Simulasyon motoruna external features enjeksiyonu.
- [x] Compare endpointinde agirlikli skor fonksiyonu.

P2
- [x] Frontend katman secimi + fark haritasi.
- [x] Data-gap gorev kartlari UI.

P3
- [x] Test suiti + CI (ilk iskelet).
- Dokumantasyon senkronizasyonu.

## 6) Kabul kriterleri (Definition of Done)
- Kod calisiyor + test geciyor.
- `README.md` guncel.
- `PROJECT_NOTES.md` session log guncel.
- Yeni endpoint varsa ornek payload ekli.
- Docker rebuild sonrasi endpoint smoke test gecmis.
- Lisans/provenance dosyalari uretilebilir.

## 7) Risk listesi ve azaltim
- Risk: ERA5 kimlik bilgisi/erişim problemleri.
  - Azaltim: credential check + retry + fallback.
- Risk: Kaynaklar arasi mekansal-zamansal uyumsuzluk.
  - Azaltim: ortak grid + zaman bucket standardi.
- Risk: Belirsizlik metrikleri yanlis yorumlanmasi.
  - Azaltim: UI'da "confidence != certainty" notu.
- Risk: Docker icinde buyuk veri indiriminin yavasligi.
  - Azaltim: cache volume + parcali ingest.

## 8) Oturum kurallari (zorunlu operasyon)
- Her oturum basinda:
  - `AGENTS.md` oku
  - `PROJECT_NOTES.md` oku
  - bu dosyadaki (ilerleme_plani.md) acik isleri kontrol et
- Her oturum sonunda:
  - `PROJECT_NOTES.md` session log gir
  - bu plandaki tamamlanan maddeleri guncelle
  - bir sonraki adimi net yaz

## 9) Bir sonraki oturuma hazir komut seti
```bat
cd /d C:\Users\Asus\Desktop\Projelerim\3b-dunya-ikizi
docker compose up --build -d
curl.exe -s http://localhost:8000/health
curl.exe -s http://localhost:8000/data/sources
curl.exe -s -X POST http://localhost:8000/data/ingest -H "Content-Type: application/json" --data-binary "@examples/ingest_request.json"
```

## 10) Bugunluk kapanis notu
Plan dosyasi olusturuldu ve detaylandirildi. Sonraki oturumun birinci isi: ERA5 gercek indirme akisinin tamamlanmasi.
