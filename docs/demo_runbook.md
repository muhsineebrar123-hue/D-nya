# Demo Runbook (23 Mart 2026)

## Hedef
Canli teslim gununde iki mod calissin:
- Offline demo (garantili)
- Hibrit demo (offline + opsiyonel canli ingest)

## Önkoşullar
- Python ortamı hazır (`requirements-dev.txt` kurulmuş)
- `scripts/test_fixture_pipeline.ps1` ve `scripts/test_golden.ps1` çalışabilir durumda
- Hibrit mod için API çalışıyorsa:
  - varsayılan `http://127.0.0.1:8000`

## 1) Offline Demo (zorunlu güvenli yol)
```powershell
.\scripts\demo_offline.ps1
```

Üretilen paket:
- `artifacts/demo_package/<timestamp>/fixture_run/manifest.json`
- `artifacts/demo_package/<timestamp>/fixture_run/stac/*`
- `artifacts/demo_package/<timestamp>/fixture_run/rasters/*.tif`
- `artifacts/demo_package/<timestamp>/golden_runs/*/metrics.json`
- `artifacts/demo_package/<timestamp>/summary.json`

## 2) Hibrit Demo (offline + canli ingest denemesi)
```powershell
.\scripts\demo_hybrid.ps1 -ApiRoot http://127.0.0.1:8000
```

Canli ingest basariliysa:
- `live_ingest_result.json` yazılır.

Canli ingest basarisizsa:
- `live_ingest_status.json` icinde hata kaydı olur.
- Offline paket yine geçerli kalır (fallback).

## 3) Prova Checklist
1. `scripts/test_fixture_pipeline.ps1` yesil
2. `scripts/test_golden.ps1` yesil
3. `scripts/demo_offline.ps1` paket uretti
4. `scripts/demo_hybrid.ps1` fallback davranisi dogru
5. Browser smoke son calismada yesil (opsiyonel ama onerilir)

## 4) Teslim Gunu Hızlı Akış (10-15 dk)
1. Offline package olustur ve `summary.json` goster.
2. STAC item + raster asset baglantisini goster.
3. Golden 8 senaryo metrik klasorunu goster.
4. Kisa hibrit ingest denemesi yap (hata olursa fallback anlat).
