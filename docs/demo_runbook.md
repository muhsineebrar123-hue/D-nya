# Demo Runbook (23 Mart 2026)

## Hedef
Teslim gunu iki yol hazir olsun:
- Offline demo (zorunlu, garantili)
- Hibrit demo (offline + canli ingest denemesi)

## On kosullar
- Repo kokunden calisiliyor.
- Python ortaminda `requirements-dev.txt` yuklu.
- `scripts/test_fixture_pipeline.ps1` ve `scripts/test_golden.ps1` calisiyor.
- Hibrit mod icin API aciksa varsayilan adres: `http://127.0.0.1:8000`.

## 1) Offline demo (tek komut)
```powershell
.\scripts\demo_offline.ps1
```

Uretilen paket:
- `artifacts/demo_package/<timestamp>/fixture_run/manifest.json`
- `artifacts/demo_package/<timestamp>/fixture_run/reports/run_report.json`
- `artifacts/demo_package/<timestamp>/fixture_run/reports/run_report.md`
- `artifacts/demo_package/<timestamp>/fixture_run/stac/*`
- `artifacts/demo_package/<timestamp>/fixture_run/rasters/*.tif`
- `artifacts/demo_package/<timestamp>/golden_runs/*/metrics.json`
- `artifacts/demo_package/<timestamp>/summary.json`

## 2) Hibrit demo (offline + canli ingest)
```powershell
.\scripts\demo_hybrid.ps1 -ApiRoot http://127.0.0.1:8000
```

- Canli ingest basariliysa `live_ingest_result.json` yazilir.
- Canli ingest basarisizsa `live_ingest_status.json` yazilir ve offline paket gecerliligini korur.

## 3) Prova checklist
1. `.\scripts\test_fixture_pipeline.ps1`
2. `.\scripts\test_golden.ps1`
3. `.\scripts\demo_offline.ps1`
4. `.\scripts\demo_hybrid.ps1 -ApiRoot http://127.0.0.1:8000`
5. `pytest -q tests/test_frontend_smoke.py` (opsiyonel ama onerilir)

## 4) Teslim gunu 10-15 dk akis
1. Offline paketi uret ve `summary.json` ac.
2. `manifest.json` ve `run_report.md` ile run zincirini goster.
3. STAC item ve raster asset baglantilarini goster.
4. Golden metrik klasorunu goster (`golden_runs`).
5. Kisa hibrit ingest denemesi yap; hata olursa fallback dosyasini (`live_ingest_status.json`) goster.
