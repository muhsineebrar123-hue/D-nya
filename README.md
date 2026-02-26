# 3B Dunya Ikizi

Counterfactual iklim, biyoceitlilik, insan baskisi ve goc etkilerini ayni simülasyon cekirdeginde test etmek icin moduler bir karar destek prototipi.

## Klasor amaci
- `src/world_twin/api`: FastAPI endpointleri
- `src/world_twin/simulation`: Simulasyon motoru ve mudahale kurallari
- `src/world_twin/models`: Istek/yanit veri modelleri
- `src/world_twin/data_pipeline`: Veri baglayici iskeletleri
- `frontend`: Cesium tabanli 3B arayuz prototipi
- `docs`: Mimari ve yol haritasi
- `examples`: Hazir JSON test payloadlari
- `scripts`: Gelistirme yardimci scriptleri

## Ek dokuman
- `docs/calisma_notu_nazim_2026-02-16.md`: Proje vizyonu, moduller, lisans stratejisi ve kalite metodolojisi calisma notu.
- `docs/demo_runbook.md`: 23 Mart teslimi icin offline/hibrit demo calistirma adimlari.
- `docs/march13_delivery_plan.md`: 13 Mart 2026 teslimi icin must-ship paket ve tarihli uygulama plani.
- `docs/SUBMODULES.md`: Opsiyonel external model submodule entegrasyon rehberi.
- `docs/TWIN_RUN.md`: Twin cycle v0 endpointi ve artifact sozlesmesi.
- `docs/two_person_collaboration.md`: 2 bilgisayar / 2 kisi paralel gelistirme, branch/PR ve cakisama azaltma rehberi.

## Kalici not duzeni (oturumlar degisse de)
- `AGENTS.md` dosyasini oku.
- `PROJECT_NOTES.md` dosyasini her gelistirme sonunda guncelle.
- Yeni gelen kisi once `PROJECT_NOTES.md` okuyarak devam etmeli.

## VS Code hizli baslangic
- Repo icine ekip standardi olarak eklendi:
  - `.vscode/extensions.json` (onerilen eklentiler)
  - `.vscode/settings.json` (ogrenme-dostu varsayilanlar)
- Ilk acilista `Install Recommended Extensions` secenegiyle tek seferde kurulum yap.
- Windows tarafinda eklentileri otomatik kurmak icin:
```powershell
.\scripts\setup_vscode_extensions.ps1
```

## 2 kisi hizli workflow
- Yeni feature branch baslat:
```powershell
.\scripts\team_start_feature.ps1 -BranchName "feat/ornek-konu"
```
- PR oncesi current branch'i `main` ile senkron et:
```powershell
.\scripts\team_sync_with_main.ps1
```
- Ayrintili kural ve is bolumu:
  - `docs/two_person_collaboration.md`
- `main` branch protection'i CLI ile basmak icin (`gh auth login` sonrasi):
```powershell
.\scripts\set_main_branch_protection.ps1
```
- Not:
  - Private repo + GitHub Free planinda branch protection API `403` verebilir.
  - Bu durumda repo'yu `public` yapmak veya GitHub `Pro/Team` plana gecmek gerekir.
- Saatlik GitHub snapshot workflow:
  - `.github/workflows/hourly-snapshot.yml` (`cron: 0 * * * *`)

## WSL + Codex hizli kurulum
- Ubuntu WSL ortami icinde tek komut:
```bash
bash scripts/setup_wsl_dev.sh
```
- Kurulum sonrasi hizli kontrol:
```bash
bash scripts/check_wsl_dev_env.sh
```

## API endpointleri
- `GET /health`
- `POST /simulate/run`
- `POST /simulate/timeline`
- `POST /simulate/counterfactual`
- `POST /simulate/compare`
- `POST /simulate/data-gaps`
- `POST /simulate/adaptive-risk`
- `GET /data/sources`
- `POST /data/ingest`
- `POST /twin/run`
- `POST /runs` (alias of `/twin/run`)
- `GET /runs/{run_id}`
- `GET /workbench/algorithms`
- `GET /workbench/algorithms/{id}/schema`
- `POST /workbench/jobs`
- `GET /workbench/jobs`
- `GET /workbench/jobs/{id}`
- `GET /workbench/jobs/{id}/logs`
- `POST /workbench/jobs/{id}/cancel`
- `GET /volume/field`
- `GET /volume/profile`
- `GET /volume/cube`
- `GET /volume/cube/binary`

Volume read notu:
- `/volume/profile` endpointi `lat+lon` ile en yakin `y/x` hucre secimini destekler.
- `/volume/field` ve `/volume/cube` endpointleri `*_stride` parametreleri ile decimation destekler.
- `/volume/cube` endpointi `lat+lon+radius` ile koordinat merkezli pencere secimini destekler.
- `/volume/cube/binary` endpointi buyuk hacim taleplerinde `binary_format=npy|npz` ile streaming binary cikti verir.
- `/volume/cube/binary` endpointinde `value_dtype=float32|float16`, `quantization=none|scale_offset`, `compression=none|gzip`, `chunk_bytes` parametreleri desteklenir.

Twin volume ROI notu:
- `POST /twin/run` isteginde `mode=volume3d` ile birlikte `roi` gonderilebilir.
- Desteklenen ilk ROI tipi: `bbox` (`bounds=[min_lon,min_lat,max_lon,max_lat]`).
- ROI uygulandiginda yanitta `roi_applied=true` gelir ve artifact `fields.zarr` attrs icinde ROI metadata tutulur.
- `era5_path` gercek NetCDF ise motor `t2m/tas` ve `tp/pr` benzeri degiskenleri okuyup
  `manifest.inputs.era5.summary` altina sicaklik/yagis ortalamasi yazar; volume taban alanlari bu ozetle ayarlanir.

Workbench notu:
- Processing algoritmalari `/workbench/algorithms` uzerinden listelenir.
- Parametre formu backend schema'si `/workbench/algorithms/{id}/schema` ile alinabilir.
- Agir lokal run'lar `/workbench/jobs` ile queue edilir; durum ve loglar jobs endpointlerinden izlenir.

## Moduler mimari prensibi (kalici)
- `api` katmani sadece kompozisyon ve HTTP adaptoru gorevi gorur.
- Is kurallari `simulation` ve `data_pipeline` katmanlarinda kalir.
- `api/main.py` dogrudan motor/connector olusturmaz, `api/container.py` uzerinden baglar.
- Katman sinirlari `tests/test_architecture_modularity.py` ile CI'da dogrulanir.

## Data contract ve reproducibility (kalici)
- Processed features veri sozlesmesi:
  - `contracts/processed_features.odcs.yaml`
  - `contracts/processed_features.schema.json`
- Senaryo/manifest sozlesmeleri:
  - `contracts/scenario_spec.schema.json`
  - `contracts/intervention_catalog.schema.json`
  - `contracts/run_manifest.schema.json`
- Ornek payloadlar:
  - `examples/processed_features_contract_sample.json`
  - `examples/scenario_spec.json`
  - `examples/intervention_catalog.json`
  - `examples/run_manifest_sample.json`

## Mudahale semasi (genisletildi)
- Tipler:
  - `introduce_species`
  - `climate_shock`
  - `coastal_salinity`
  - `migration_push`
  - `quarantine`
  - `restoration`
  - `corridor_open`
  - `corridor_close`
  - `bio_control`
- Alanlar:
  - `intensity` (0-1)
  - `start_step` (varsayilan `0`)
  - `duration_steps`
  - `side_effect_factor` (0-1, varsayilan `0.25`)
  - `cost_factor` (0-10, varsayilan `1.0`)

## Lokal kurulum
```bat
python -m venv .venv
.\.venv\Scripts\activate
pip install -r requirements.txt
pip install -r requirements-dev.txt
pip install -e .
uvicorn world_twin.api.main:app --reload --port 8000
```

Geo profile (COG/strict fixture pipeline icin):
```bat
pip install --only-binary=:all: -r requirements-geo.txt
pip install -e ".[geo]"
```

Windows bootstrap:
```powershell
.\scripts\bootstrap_geo.ps1
```
Not:
- Varsayilan olarak core/dev + geo kurulumunu yapar ve strict fixture pipeline'i da calistirir.
- Sadece kurulum yapmak icin: `.\scripts\bootstrap_geo.ps1 -SkipFixture`
- Core/dev kurulumunu atlamak icin: `.\scripts\bootstrap_geo.ps1 -SkipCore`

Test:
```bat
pip install -r requirements-dev.txt
set PYTHONPATH=src
pytest -q
```

Mimari sinir testlerini tek basina calistirmak icin:
```bat
set PYTHONPATH=src
pytest -q tests/test_architecture_modularity.py
```

Lint (testten once):
```bat
ruff check src tests scripts tools
set PYTHONPATH=src
python scripts/lint_architecture.py
python scripts/validate_contracts.py
```

Cross-check validation gate (opsiyonel, bash):
```bash
bash scripts/validate_contracts.sh
```

Golden regression:
```bash
bash scripts/test_golden.sh
```
```powershell
.\scripts\test_golden.ps1
```

Golden kapsama matrisi:
```bat
python scripts/generate_coverage_matrix.py
```
- Cikti: `docs/golden_coverage_matrix.md`

Fixture pipeline (strict STAC + strict COG):
```bash
bash scripts/test_fixture_pipeline.sh
```
```powershell
.\scripts\test_fixture_pipeline.ps1
```
Not:
- Bu adim geo profile ister (`rasterio` + `rio-cogeo`).
- Eksikse script net hata mesaji verir.

Demo package:
```powershell
.\scripts\demo_offline.ps1
.\scripts\demo_hybrid.ps1 -ApiRoot http://127.0.0.1:8000
```

Release gate (go/no-go):
```powershell
.\scripts\release_gate.ps1 -Profile quick
.\scripts\release_gate.ps1 -Profile full
```

Opsiyonel external submodule kurulum:
```bash
bash scripts/add_submodules.sh --core
git submodule update --init --recursive
```
```powershell
powershell -ExecutionPolicy Bypass -File scripts/add_submodules.ps1 -Core
git submodule update --init --recursive
```

CESM alt modullerini tek tek acmak icin (20'li manuel liste):
```powershell
powershell -ExecutionPolicy Bypass -File scripts/init_cesm_submodules.ps1 -ListOnly
powershell -ExecutionPolicy Bypass -File scripts/init_cesm_submodules.ps1 -RewriteSshToHttps
```
```bash
bash scripts/init_cesm_submodules.sh --list-only
bash scripts/init_cesm_submodules.sh --rewrite-ssh-to-https
```

Run manifest uretimi:
```bat
set PYTHONPATH=src
python scripts/generate_run_manifest.py --run-id <run_id>
```

Varsayilan davranis:
- `runs/<run_id>/stac/` altinda otomatik STAC `catalog.json`, `collection.json` ve `items/*.json` uretilir.
- Uretilen STAC item referanslari otomatik olarak `runs/<run_id>/manifest.json` icine yazilir.
- COG bagimliliklari kuruluysa `runs/<run_id>/rasters/*.tif` katmanlari da uretilir ve manifeste yazilir.
- Otomatik STAC'i kapatmak icin:
  - `python scripts/generate_run_manifest.py --run-id <run_id> --skip-auto-stac`
- Otomatik COG'u kapatmak icin:
  - `python scripts/generate_run_manifest.py --run-id <run_id> --skip-auto-cog`
- COG export hatalarinda fail etmek icin:
  - `python scripts/generate_run_manifest.py --run-id <run_id> --strict-cog`

Frontend + API smoke test:
```bat
set PYTHONPATH=src
pytest -q tests/test_frontend_smoke.py
```

Browser smoke test (opsiyonel, canli click-flow):
```bat
.\scripts\run_browser_smoke.ps1
```

CI:
- GitHub Actions workflow: `.github/workflows/ci.yml`
- Manuel release-candidate gate workflow: `.github/workflows/release-gate.yml` (`workflow_dispatch`, profile=`quick|full`)
- Joblar:
  - `lint`: Ruff + architecture lint (testten once zorunlu)
  - `lint` icinde contract validation da zorunlu (`scripts/validate_contracts.py`)
  - `test`: unit/API/smoke testleri
  - `golden`: deterministic golden scenario kosusu (`scripts/test_golden.sh`) + artifact upload
  - `determinism`: ayni senaryo + ayni seed icin checksum esitligini dogrular
  - `perf-smoke`: long-horizon referans senaryoda hiz kapisi
  - `cog-validation`: fixture pipeline ile strict STAC + strict COG dogrulama
  - `browser-smoke`: Playwright ile canli click-flow smoke testi

Frontend:
- `frontend/index.html` dosyasini tarayicida ac
- API adresini degistirmek icin query param kullan:
  - `frontend/index.html?apiRoot=http://127.0.0.1:8000`
- Yeni UI ozellikleri:
  - Katman yonetimi: `habitat`, `biodiversity`, `human pressure`, `uncertainty` toggle + opacity
  - Timeline modu: adim slider + play/pause
  - A/B fark modu: baseline ve candidate senaryo farklarini harita uzerinde izleme
  - Data-gap paneli: `/simulate/data-gaps` onerilerini kart listesi olarak gosterme

Desktop Workbench (PySide6 + PyVista):
- Tek komut local baslatma (API + desktop):
```powershell
.\scripts\start_workbench.ps1
```
- Sadece desktop baslatma (API zaten calisiyorsa):
```powershell
.\scripts\start_workbench.ps1 -SkipApi
```
- Windows executable build (PyInstaller):
```powershell
.\scripts\build_workbench_installer.ps1
```
- Workbench acilisinda globe artik stilize `kita/okyanus` renk dagilimi ve yari-seffaf atmosfer kabugu ile gelir.
- Toolbar'daki `Earth` secicisi ile `Stylized` ve `Data-driven` modlari arasinda gecis yapilabilir.
- `Data-driven` mod once `examples/world_landmask_natural_earth_50m.geojson` verisini kullanir; yoksa otomatik olarak `examples/world_landmask_coarse.geojson` fallback'ine doner.
- Toolbar'da `Auto Rotate` secimi acikken dunya kabugu surekli doner; kapatilarak sabitlenebilir.
- Toolbar'da `Clouds` secimi ile atmosfer ustundeki dinamik bulut katmani acilip kapatilabilir.
- Toolbar'da `Cloud Speed` ve `Cloud Intensity` kontrolleri ile bulut hareket hizi ve yogunlugu demo sirasinda ayarlanabilir.
- Toolbar'da `Day/Night` secimi ile globe uzerinde terminator bandi (gece-gunduz golgelendirme) acilip kapatilabilir.
- Toolbar'da `Coastlines` secimi ile kara siniri cizgileri overlay olarak acilip kapatilabilir.
- Yuksek cozumlu kara maskesi Natural Earth 50m `land` GeoJSON kaynagindan derive edilmistir.
- Layer Tree'de volume katmani secildiginde Properties panelinde Layer Inspector acilir.
- Layer Inspector: `t`/`z` dilimi, `opacity`, `palette`, `Play Timeline/Pause Playback`, `Playback Speed`, `Prefetch adjacent t slices`, `Prefetch Radius`, `Reset Cache` ve `Reload Slice` kontrollerini sunar.
- Toolbar'da `Reset All Caches` aksiyonu tum layer cache bellegini tek tikla temizler.
- Toolbar'da `Export Diagnostics JSON` aksiyonu anlik telemetry snapshot'unu `.json` olarak disa aktarir.
- Toolbar'da `Compare Diagnostics JSON` aksiyonu iki snapshot dosyasini secip fark raporu uretir.
- Toolbar'da `Cache H/M` etiketi layer slice cache hit/miss sayaclarini canli gosterir.
- Status bar'da `Prefetch Q/D/F` ozeti prefetch kuyruk/success/fail sayaçlarini canli gosterir.
- Layer Tree tooltip'i her katman icin `cache_slices`, `cache_mb` ve `pending_prefetch` degerlerini gosterir.
- `Diagnostics` dock'u prefetch latency p50/p95 ve per-layer cache utilization bilgisini canli gosterir.
- `Diagnostics Compare` dock'u secilen iki diagnostics JSON snapshot'u arasindaki deltalari listeler.
- `Twin Volume3D Run` secildiginde `scenario_path`/`era5_path` alanlari varsayilan olarak
  `examples/workbench_scenario.json` ve `examples/workbench_era5.nc` ile dolar.
- `scenario_path` ve `era5_path` alanlarinda `...` butonu ile dosya secimi yapilabilir.
- `feature_run_id` alani `data/processed/<run_id>/features.json` klasorlerinden secim sunar;
  secildiginde Workbench run deterministic init'i bu features dosyasini kullanir.
- `feature_run_id` seciminde form altinda `Feature Preview` satiri gorunur (`cell_count`, `generated_at`, `modified_at`).
- `Use Latest Processed Run` butonu en son guncellenen gecerli `feature_run_id` degerini tek tikla uygular.
- `Run Adaptive Risk Screen` butonu `scenario_path` tabanli olarak `/simulate/adaptive-risk` cagrisi yapar ve sonucunu `Adaptive Risk Screen` dock'unda ozetler.
- Adaptive risk icin formda ayarlanabilir kontrol alanlari vardir:
  - `Adaptive intro intensity`
  - `Adaptive migration intensity`
  - `Adaptive sea level rise (m)`
  - `Adaptive region id`
  - `Adaptive candidate species`
- `Adaptive region id` ve `Adaptive candidate species` alanlari, secili `scenario_path` dosyasinda
  `meta.adaptive_risk` (yoksa `meta`) altinda deger varsa form acilisinda otomatik doldurulur.
- `Reload Context From Scenario` butonu bu iki alani secili `scenario_path` metadata'sindan
  yeniden yukler (bulunamazsa varsayilan degerlere doner).
- `Adaptive region id` ve `Adaptive candidate species` icin `Keep Manual Value` secilirse
  context reload bu alanlari degistirmez.
- Alanlar bos gonderilirse backend ayni ornek dosyalari otomatik kullanir ve path'leri repo kokune gore resolve eder.
- `overrides_patch` ve `volume` alanlari JSON metni olarak girildiginde backend'e dogru tipte iletilir.
- Son `done` run parametreleri algoritma bazli olarak `outputs/workbench_form_values.json` dosyasina yazilir ve form tekrar acildiginda otomatik yuklenir.

## Ornek testler
```bat
curl -X POST http://localhost:8000/simulate/run ^
  -H "Content-Type: application/json" ^
  --data-binary "@examples/simulate_run.json"
```

Processed feature ile deterministic baslangic:
```bat
curl -X POST http://localhost:8000/simulate/run ^
  -H "Content-Type: application/json" ^
  --data-binary "@examples/simulate_run_with_features.json"
```

Scenario spec ornegi:
```bat
type examples\scenario_spec.json
```

Politika portfoy ornegi (gecikmeli + maliyet katsayili mudahaleler):
```bat
curl -X POST http://localhost:8000/simulate/run ^
  -H "Content-Type: application/json" ^
  --data-binary "@examples/simulate_run_policy_portfolio.json"
```

```bat
curl -X POST http://localhost:8000/simulate/counterfactual ^
  -H "Content-Type: application/json" ^
  --data-binary "@examples/simulate_counterfactual.json"
```

```bat
curl -X POST http://localhost:8000/simulate/compare ^
  -H "Content-Type: application/json" ^
  --data-binary "@examples/simulate_compare.json"
```

Compare endpointi opsiyonel agirliklar:
- `habitat_weight`
- `biodiversity_weight`
- `human_pressure_weight`
- `uncertainty_weight`
- `cost_weight`

Yanitta:
- `baseline_score`, `candidate_score`, `score_delta`, `weights_used`
- `baseline_intervention_cost`, `candidate_intervention_cost`, `delta_intervention_cost`

```bat
curl -X POST http://localhost:8000/simulate/data-gaps ^
  -H "Content-Type: application/json" ^
  --data-binary "@examples/simulate_data_gaps.json"
```

Adaptive risk screening (species + emergence + migration):
```bat
curl -X POST http://localhost:8000/simulate/adaptive-risk ^
  -H "Content-Type: application/json" ^
  --data-binary "@examples/simulate_adaptive_risk.json"
```

```bat
curl.exe -X POST http://localhost:8000/data/ingest ^
  -H "Content-Type: application/json" ^
  --data-binary "@examples/ingest_request.json"
```

Ingest ciktilari:
- `data/raw/<run_id>/manifest.json`
- `data/raw/<run_id>/<source>.json`
- `data/raw/<run_id>/<source>.provenance.json`
- ERA5 seciliyse: `data/raw/<run_id>/era5.nc`

Normalize (hamdan ozellige):
```bat
.\scripts\build_features.ps1 -RunId <run_id>
```

Normalize ciktilari:
- `data/processed/<run_id>/features.json`
- `runs/<run_id>/manifest.json` (varsayilan olarak uretilir, `-SkipRunManifest` ile kapanir)
- `runs/<run_id>/stac/catalog.json` + `runs/<run_id>/stac/items/*.json` (manifest uretilirken otomatik)
- `runs/<run_id>/rasters/*.tif` (rasterio + rio-cogeo varsa otomatik)

Simulasyon isteginde opsiyonel alanlar:
- `feature_run_id`: `data/processed/<run_id>/features.json` kullanir
- `feature_file`: dogrudan features dosya yolu (varsa `feature_run_id` yerine kullanilir)

`/simulate/run` ve `/simulate/timeline` ciktilarinda mudahale etkisi icin:
- `total_intervention_cost`
- `applied_interventions`
- timeline noktalarinda `cumulative_intervention_cost`

## Docker ile calistirma
```bat
docker compose up --build
```

Erisim:
- API: `http://localhost:8000`
- Frontend: `http://localhost:8080`

Kapatma:
```bat
docker compose down
```

ERA5 icin opsiyonel ortam degiskenleri:
- `CDSAPI_URL`
- `CDSAPI_KEY`

Not:
- ERA5 gercek indirme akisi `cdsapi` ile calisir. Kimlik bilgisi yoksa kaynak `skipped` doner.
