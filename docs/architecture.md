# Mimari Ozeti

## Cekirdek prensipler
- Moduler: iklim, ekoloji, evrim, goc modulleri ayrik ama ortak durum vektorunde bulusur.
- Karsi-olgusal: tek kosu yerine mikro-senaryo dagilimlari.
- Belirsizlik-once: her ciktida guven ve veri-acigi izi.

## Moduler katmanlar (uygulama sinirlari)
- `api`:
  - HTTP endpointleri + request/response baglama katmani.
  - Kompozisyon giris noktasi: `api/container.py`.
- `simulation`:
  - Cekirdek model davranisi.
  - Bilesenlere ayrildi:
    - `components/initialization.py`
    - `components/timeline.py`
    - `components/demography.py`
    - `components/dispersal.py`
    - `components/adaptation.py`
    - `components/step.py`
    - `components/scoring.py`
  - `engine.py` yalnizca orkestrasyon gorevi gorur:
    - timeline derleme
    - tick bazli `step(...)`
    - tick bazli `score(...)`
- `data_pipeline`:
  - Dis veri baglayicilari ve normalize akisi.
- `models`:
  - Katmanlar arasi paylasilan schema sozlesmeleri.

Bu sinirlarin korunmasi otomatik testle saglanir:
- `tests/test_architecture_modularity.py`
- `scripts/lint_architecture.py` (testten once lint asamasinda calisir)

## Contract katmani
- Veri ve kosu sozlesmeleri `contracts/` altinda tutulur:
  - processed features (ODCS + JSON Schema)
  - scenario spec
  - intervention catalog
  - run manifest
- Bu sozlesmeler lint asamasinda zorunlu validate edilir:
  - `scripts/validate_contracts.py`
  - `scripts/validate_contracts.sh` (ODCS CLI/STAC/COG kontrolleri varsa ek dogrulama)

## STAC baglantisi
- Run manifest uretimi sirasinda processed features snapshot icin static STAC uretilir:
  - `runs/<run_id>/stac/catalog.json`
  - `runs/<run_id>/stac/collection.json`
  - `runs/<run_id>/stac/items/<run_id>-processed-features.json`
- Manifest `outputs.stac_items` alani bu item yolunu otomatik referanslar.
- COG bagimliliklari varsa ayni adimda raster katmanlar:
  - `runs/<run_id>/rasters/*.tif`
  - manifest `outputs.rasters`
  - STAC item `assets` altina `layer_*` anahtarlariyla eklenir.
- Geo profile:
  - `requirements-geo.txt` veya `pip install -e ".[geo]"`
  - strict COG fixture kapisinda zorunludur.

## MVP veri akisi
1. Veri baglayicilari ham katmanlari ceker (ERA5, WorldCover, GBIF).
2. On-isleme katmani ortak grid formatina donusturur.
3. Simulasyon cekirdegi zaman adimlarinda durumu gunceller.
4. API sonuc ve nedensel izleri frontend'e sunar.

## Ingest ve provenance
- `POST /data/ingest` secilen kaynaklardan veri ceker.
- Her kosu `data/raw/<run_id>/` altina yazilir.
- `manifest.json` + `<source>.provenance.json` dosyalari lisans, kaynak ve istek metaverisini saklar.
- ERA5 seciliyse `era5.nc` dosyasi ayni klasore indirilir.

## Normalize pipeline (MVP)
- `python -m world_twin.data_pipeline.normalize --run-id <run_id>` komutu
  `data/raw/<run_id>/` ciktilarini okuyup
  `data/processed/<run_id>/features.json` olusturur.
- Bu dosya hucre bazli birlesik feature setini (iklim + biyoceitlilik + baski + belirsizlik) tasir.

## Features -> simulation baglantisi
- `ScenarioRequest` icindeki opsiyonel alanlar:
  - `feature_run_id`
  - `feature_file`
- Motor, bu dosyadan ortalama baslangic dagilimlarini okuyup grid durumunu deterministic olarak initialize eder.

## Cikti turleri
- Ortalama risk/uygunluk gostergeleri
- Zaman serisi (timeline) adimlari
- p10-p90 belirsizlik araliklari
- Nedensel iz (hangi mudahale hangi degisimi tetikledi)
- A/B senaryo karsilastirma skorlari
- Veri acigi ve saha toplama onerileri

## Simulasyon state semasi (array-native)
- State cekirdegi:
  - `N[cells, groups]`
  - `Z[cells, groups, traits]`
  - `V[cells, groups, traits]`
- Grid komsuluk topolojisi bir kez precompute edilir:
  - `neighbor_ptr`
  - `neighbor_index`
  - `neighbor_row_ids`
- Tick sirasi sabittir:
  - demography -> dispersal -> adaptation -> intervention effects -> scoring

## Golden regresyon kapisi
- Deterministik senaryolar:
  - `golden/scenarios/*.json`
- Beklenen metrik snapshot:
  - `golden/expected/*_expected_metrics.json`
- Tolerans ayarlari:
  - `golden/tolerances.json`
- Kosu ve karsilastirma:
  - `scripts/test_golden.sh`
  - `scripts/test_golden.ps1`
  - `tools/run_golden.py`
  - `tools/compare_golden.py`

## Fixture pipeline kapisi
- Fixture veri seti:
  - `tests/fixtures/raw/fixture-run-001/`
  - `tests/fixtures/processed/fixture-run-001/features.json`
- Strict dogrulama akisi:
  - `scripts/test_fixture_pipeline.sh`
  - `scripts/test_fixture_pipeline.ps1`
- Bu akis:
  - run manifest uretir
  - STAC katalogunu validate eder
  - COG ciktilarini strict mode validate eder

## Mudahale davranisi (B1 genisleme)
- Mudahaleler artik zamanlanabilir:
  - `start_step` + `duration_steps` ile aktif pencere tanimi
- Her mudahale tipinde:
  - `side_effect_factor`: yan etki siddeti
  - `cost_factor`: adim bazli maliyet katsayisi
- Motor, kosu boyunca:
  - `total_intervention_cost`
  - `applied_interventions`
  - timeline uzerinde `cumulative_intervention_cost`
  metriklerini raporlar.

## Compare skor modeli
- `POST /simulate/compare` policy-driven agirliklar kabul eder:
  - habitat
  - biodiversity
  - human_pressure
  - uncertainty
  - cost
- Motor agirliklari normalize edip su objective'i hesaplar:
  - `score = w_h*habitat + w_b*biodiversity - w_p*human_pressure - w_u*uncertainty - w_c*normalized_cost`
- `normalized_cost = total_intervention_cost / (1 + total_intervention_cost)` ile maliyet terimi [0,1) araligina sikistirilir.
- Recommendation, `candidate_score - baseline_score` isaretine gore verilir.
