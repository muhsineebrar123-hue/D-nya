# 3B Dunya Ikizi: Iklim Krizi, Biyocesitlilik, Evrim ve Toplu Goc Icin Karsi-Olgusal Simulasyon ve Karar Destek Platformu

Calisma Notu (Nazim icin taslak)  
Tarih: 2026-02-16

## 1) Tek Paragrafta Proje Tanimi
Bu proje; 3B bir Dunya uzerinde, her noktanin (kara/deniz/atmosfer) iklim-cevre kosullari, tur topluluklari, insan yerlesimi ve altyapi dinamikleriyle temsil edildigi; kullanicilarin zaman surgusu ve senaryo dallari ile "bir turu bir bolgeye getir", "iklim soku uygula", "kiyi taskini-tuzlanma baslat", "toplu goc tetikle" gibi mudahaleler yapabildigi; sistemin ise karsi-olgusal (counterfactual) mikro-senaryolar ureterek ekolojik ag tepkilerini, evrimsel adaptasyonu, kesfedilmemis tur olasiliklarini ve insan-doga geri beslemelerini birlikte hesaplayip belirsizlikleri gorunur kilan, aciklanabilir (neden-sonuc izi cikaran) bir dijital laboratuvar / karar destek yazilimidir.

## 2) Neyi Cozuyor? Neden "Dunya Ikizi" Yetmiyor?
Mevcut cozumlerin cogunda iklim, istilaci tur, afet veya goc ayri ayri modellenir. Gercekte kriz zinciri birlesiktir:

- iklim soku -> habitat kaymasi
- ekolojik ag kirilmasi -> istilaci patlamasi / hastalik baskisi
- tarim-su krizi -> toplu goc
- yeni arazi kullanimi -> daha fazla habitat parcalanmasi

Bu platformun iddiasi, bu zinciri tek bir 3B simulasyon cekirdeginde birlestirip su soruya kanitli yanit vermektir:

- hangi mudahale
- hangi kosulda
- hangi yan etkiyle
- ne kadar ise yarar

Sistem tek "dogru harita" vermez; belirsizlik ve veri acigini birincil cikti yapar:

- nerede emin degiliz?
- hangi veri toplanirsa belirsizlik en cok azalir?
- hangi sensor/ornekleme plani bilgi kazanci saglar?

## 3) Cekirdek Mimari (Tek Cumlelik Bilesenler)
- 3B kure + cok-cozunurlu grid: Kuresel olcekte kaba, kritik bolgelerde adaptif.
- Zaman motoru: Gecmisten bugune kalibrasyon, gelecekte A/B/C senaryo dallanmasi.
- Karsi-olgusal giris motoru: "Su tur burada olsaydi?" sorusu icin mikro-senaryolar.
- Cok-katmanli durum vektoru: iklim, arazi, su, toprak, yangin, ekolojik ag, genetik, insan.
- Aciklanabilirlik: Her cikti icin nedensellik izi.
- Belirsizlik ve dogrulama: Guven puani + saha dogrulama gorev onerileri.

## 4) 3B Dunya Simulasyonuna Eklenecek Moduller

### A) "Bir canliyi bir bolgeye getir" motoru
- Karsi-olgusal mikro-senaryo jenerasyonu:
  - birey sayisi, mevsim, tasima yolu, genetik cesitlilik, karantina seviyesi gibi parametrelerle binlerce varyant.
- Cok-olcekli yayilim:
  - diffusion + jump + corridor ayni anda.
- Etkilesimli ekolojik ag:
  - av-avci, rekabet, mutualizm, parazit-konak baglari.
- Uyarlanabilir yonetim:
  - karantina, avlama, biyolojik kontrol, restorasyon, koridor kapatma.
  - maliyet-etki-yan etki-zaman gecikmesi birlikte.

### B) Evrim + adaptasyon
- Hizli adaptasyon (trait-based):
  - isi toleransi, kuraklik dayanimi gibi ozellikler secilimle kayar.
- Kurucu etki ve genetik darbohaz:
  - kucuk populasyonlarin orta vadeli kirilganligi.
- Yerel uyum <-> gen akis dengesi.
- Evolutionary lag ve esik davranislari.
- Opsiyonel alt-turlesme / turlesme modulu.

### C) "Kesfedilmemis tur" cikarimi
- Gizli biyocesitlilik cikarimi:
  - seyrek gozlem + habitat + komsuluk tabanli olasiliksal tahmin.
- Sanal eDNA katmani:
  - akisa gore sinyal tasinimi ve ters problem cikarimi.
- Fenoloji imzasi:
  - uydu zaman serilerinden topluluk parmak izi.
- Anomali-temelli kesif gorevleri:
  - "nerede, hangi sensorle, ne siklikta" otomatik plan.

### D) Iklim krizi baglantisini guclendiren eklentiler
- Deniz seviyesi + taskin + tuzlanma zinciri.
- Asiri olay ureticisi:
  - sel, sicak dalgasi, firtina, yangin.
- Yangin rejimi + tohum bankasi.
- Mikroiklim ve topografik golgelenme etkileri.

### E) Toplu goc (insan) + doga etkilesimi
- Goc itici-cekici fonksiyonu:
  - su, is, saglik, altyapi, sicak stresi, tarim verimi, guvenlik.
- Rota ve kapasite kisitlari:
  - yol agi, sinirlar, merkezler, barinma kapasitesi.
- Gocun ekosistem geri beslemesi:
  - yeni yerlesim -> arazi degisimi -> habitat parcalanmasi.
- Sosyal kirilganlik katmani:
  - yas, gelir, saglik erisimi etkisi.

### F) Arayuzde "3B Dunyayi kaydiriyoruz" hissi
- Zaman surgusu + alternatif zaman cizgileri.
- Katman karistirma (risk miksaji).
- Nedensellik izi (causal trace).
- Belirsizlik katmani ve veri toplama onerileri.
- Karar-portfoy optimizasyonu (Pareto cephesi).

## 5) Benzer Seyler Yapildi mi? Bizim Farkimiz Ne?
Literatur ve acik kaynakta parcali guclu cozumler vardir (InVEST, Map of Life, Madingley, RangeShifter2, CDMetaPOP vb.). Bu platformun farki:

- Butunlesik nedensellik: iklim-ekoloji-genetik-insan bagli simulasyon grafi.
- Karsi-olgusal tasarim: tek kosu degil olasilik dagilimlari.
- Kesif-odaklilik: bilinmeyen turler icin tahmin + gorev cikarimi.
- Belirsizlik-once yaklasimi: emin olunmayan alanlarin acik gosterimi.
- Modern standart entegrasyonu: STAC/COG ile moduler, degistirilebilir yapilar.

## 6) Acik Kaynak / Lisans Stratejisi
Iki katman vardir:

- cekirdek yazilim lisansi
- veri + ucuncu parti arac lisanslari

Oncelikli pratik:

- cekirdek icin Apache-2.0 veya MIT
- veri tarafinda her kaynagin lisans/provenance bilgisini metaveride saklama
- ciktilarda otomatik "Kaynaklar ve Lisanslar" dosyasi uretimi

Kritik not:

- GBIF gibi kaynaklarda kayit bazli lisans degisken olabilir (CC0 / CC-BY / CC-BY-NC).

## 7) Yazilim / Veri Envanteri (Kisa)

| Katman | Kaynak / Yazilim | Rol | Not |
|---|---|---|---|
| Tur gozlemi | GBIF | Baslangic dagilimi + dogrulama | https://www.gbif.org/ |
| Deniz biyocesitlilik | OBIS | Denizel occurrence | https://obis.org/ |
| Istilaci profilleri | GISD | Etki ve yayilim yolu bilgisi | https://iucngisd.org/ |
| Iklim forcing | ERA5 | Iklim degiskenleri ve olay uretimi | https://cds.climate.copernicus.eu/ |
| Atmosfer | CAMS | Hava kalitesi ve duman etkileri | https://ads.atmosphere.copernicus.eu/ |
| Arazi ortusu | ESA WorldCover | Habitat siniflandirma | https://esa-worldcover.org/ |
| Toprak | SoilGrids | Toprak ozellikleri + belirsizlik | https://soilgrids.org/ |
| Su yuzeyi | JRC Global Surface Water | Sulak alan ve su degisimi | https://global-surface-water.appspot.com/ |
| Yangin | NASA FIRMS | NRT yangin hotspot | https://firms.modaps.eosdis.nasa.gov/ |
| Sel/hidroloji | GloFAS | Taskin tahminleri | https://global-flood.emergency.copernicus.eu/ |
| Nufus | WorldPop | Toplu goc/kirilganlik girdisi | https://www.worldpop.org/ |
| Veri kesfi | Planetary Computer | STAC tabanli erisim | https://planetarycomputer.microsoft.com/ |
| Hizli prototip | Earth Engine | Buyuk olcek uzaktan algilama | https://earthengine.google.com/ |
| SDM | MaxEnt | Tur dagilim modelleme | https://biodiversityinformatics.amnh.org/open_source/maxent/ |
| Evrim | SLiM | Populasyon genetik simulasyonlari | https://messerlab.org/slim/ |
| Dijital evrim | Avida | Evrim deneyleri | https://avida.devosoft.org/ |
| 3B Dunya | CesiumJS | Web 3B kure + zaman | https://cesium.com/platform/cesiumjs/ |
| CBS | QGIS / GDAL / PostGIS | Hazirlama ve uzamsal veri yonetimi | https://qgis.org/ |
| Ajan tabanli | Mesa / NetLogo | Goc karar kurallari prototipi | https://mesa.readthedocs.io/ |

## 8) MVP -> V2 -> V3 Yol Haritasi

### MVP (8-10 hafta)
- 3B kure + katman + zaman surgusu
- Basit habitat uygunlugu + yayilim (diffusion + corridor)
- Belirsizlik haritasi
- En az 3 kaynakla veri boru hatti (ERA5 + WorldCover + GBIF)

### V2 (12-16 hafta)
- Karsi-olgusal mikro-senaryo jenerasyonu
- Basit ekolojik ag
- Toplu goc modulu (WorldPop + taskin)
- Nedensellik izi/aciklanabilirlik raporu

### V3 (uzun soluklu)
- Evrim/genetik modul (SLiM entegrasyonu)
- Kesfedilmemis tur cikarimi (anomali + eDNA)
- Mudahale portfoy optimizasyonu
- Saha dogrulama gorev planlayici

## 9) Secilmis Resmi Kaynaklar (Atif icin)
- ERA5: https://cds.climate.copernicus.eu/
- CAMS: https://ads.atmosphere.copernicus.eu/
- ESA WorldCover: https://esa-worldcover.org/
- SoilGrids: https://www.isric.org/explore/soilgrids
- NASA FIRMS: https://firms.modaps.eosdis.nasa.gov/
- JRC Global Surface Water: https://developers.google.com/earth-engine/datasets/catalog/JRC_GSW1_4_GlobalSurfaceWater
- WorldPop: https://www.worldpop.org/
- GBIF lisans notlari: https://www.gbif.org/terms/licences
- GloFAS: https://global-flood.emergency.copernicus.eu/
- CesiumJS: https://cesium.com/platform/cesiumjs/

## 10) Yazilim Mukemmelligi Metodolojisi (Urunlestirme ve Operasyon)

### 10.1 Kalite sozlesmesi (SLO + KPI)
- Guvenilirlik: crash-free oran, hata butcesi, MTTR
- Performans: p95/p99 gecikme, step/saniye, bellek tavani
- Bilimsel dogruluk: kalibrasyon, belirsizlik kapsami, regresyon tutarliligi
- Guvenlik: bagimlilik zafiyet taramasi, secret sizintisi yok
- Surdurulebilirlik: modul sinirlari + dokumantasyon + runbook

### 10.2 Hata yonetimi ve RCA
- Hata siniflari: domain / altyapi / bug
- Tekil kimlik: scenario_id, run_id, seed, timestep, correlation_id
- RCA kalibi: Belirti -> Etki -> Kok neden -> Duzeltme -> Onleyici tedbir -> Test

### 10.3 Savunmaci programlama
- Giris dogrulama: schema + range + eksik alan
- Invariantlar: negatif nufus yok, olasiliklar [0,1], zaman tek yonlu
- Fail-fast: kritik varsayim bozuldugunda erken hata

### 10.4 Observability
- Yapisal log
- Metrikler
- Dagitik trace
- Alarm kurallari (hata butcesi, p95 sapmasi, bellek sizintisi, kuyruk birikmesi)

### 10.5 Performans
- Profiling (CPU/bellek/IO)
- Cache anahtari ve TTL disiplinli tasarim
- PostGIS indeksleme stratejisi

### 10.6 Mimari sinirlar
- Domain katmani
- Use-case katmani
- Adapter katmani
- Altyapi katmani
- Kural: Domain, altyapi ayrintisini bilmez.

### 10.7 Test stratejisi
- Unit
- Integration
- E2E
- Property-based
- Regresyon havuzu
- Yuk/benchmark testleri

### 10.8 CI/CD kalite kapilari
- Lint/format
- Tip kontrol
- Test + coverage esikleri
- SCA + secret scanning
- Reproducible build
- Release note + risk notu

### 10.9 Veri yonetisimi
- Provenance kaydi
- Run manifest (seed, params, data snapshot, commit hash)
- Schema versioning
- Otomatik atif dosyasi

### 10.10 Bu proje icin repo/modul iskeleti (oneri)
- simulation-core/
- scenario-engine/
- data-platform/
- geo-serving/
- api-gateway/
- ui-cesium/
- ops/

### 10.11 14 gunluk kalite sprinti (oneri)
- Gun 1-2: log/metrik standardi
- Gun 3-4: test altyapisi + determinism kilidi
- Gun 5-6: CI kalite kapilari
- Gun 7-8: cache + benchmark
- Gun 9-10: DB migrasyon + indeks + yavas sorgu raporu
- Gun 11-12: run manifest + otomatik rapor ekleri
- Gun 13-14: regresyon havuzu + incident/runbook

## 11) Not
Bu dokuman, teknik vizyonu tek yerde toplamak icin hazirlanan calisma notudur. Uygulama onceligi, repo icindeki aktif yol haritasi ve deadline kisitlarina gore belirlenmelidir.
