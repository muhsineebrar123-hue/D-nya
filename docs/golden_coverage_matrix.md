# Golden Coverage Matrix

Legend:
- M1 Contracts/Schema
- M2 Run Manifest Chain
- M3 STAC/Asset Resolve
- M4 COG/Geo Validation
- M5 Simulation Core
- M6 Scenario Engine (timeline/counterfactual/compare)
- M7 Export and Artifacts
- M8 API Surface
- M9 Frontend Smoke
- M10 CI Gate Integration

| Scenario | Scenario ID | Steps | Init | Interventions | Concepts | M1 | M2 | M3 | M4 | M5 | M6 | M7 | M8 | M9 | M10 | Gate |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| all2300_global_high.json | golden-all2300-global-high | 240 | random | climate_shock,coastal_salinity,restoration | timeline,long_horizon,random_init,counterfactual_interventions,intervention:climate_shock,intervention:coastal_salinity,intervention:restoration,compare_weights,pack:all2300,band:high,grid:global_coarse | 1 | 1 | 1 | 0 | 1 | 1 | 1 | 0 | 0 | 1 | golden + determinism + perf |
| all2300_global_low.json | golden-all2300-global-low | 240 | random | corridor_open,restoration | timeline,long_horizon,random_init,counterfactual_interventions,intervention:corridor_open,intervention:restoration,compare_weights,pack:all2300,band:low,grid:global_coarse | 1 | 1 | 1 | 0 | 1 | 1 | 1 | 0 | 0 | 1 | golden + determinism + perf |
| all2300_global_mid.json | golden-all2300-global-mid | 240 | random | climate_shock,migration_push,restoration | timeline,long_horizon,random_init,counterfactual_interventions,intervention:climate_shock,intervention:migration_push,intervention:restoration,compare_weights,pack:all2300,band:mid,grid:global_coarse | 1 | 1 | 1 | 0 | 1 | 1 | 1 | 0 | 0 | 1 | golden + determinism + perf |
| all2300_hotspot_zoom.json | golden-all2300-hotspot-zoom | 180 | random | bio_control,quarantine,restoration | timeline,long_horizon,random_init,counterfactual_interventions,intervention:bio_control,intervention:quarantine,intervention:restoration,compare_weights,pack:all2300,band:mid,grid:hotspot_zoom | 1 | 1 | 1 | 0 | 1 | 1 | 1 | 0 | 0 | 1 | golden + determinism + perf |
| all2300_sensitivity_mini.json | golden-all2300-sensitivity-mini | 120 | random | corridor_open,migration_push | timeline,long_horizon,random_init,counterfactual_interventions,intervention:corridor_open,intervention:migration_push,compare_weights,pack:all2300,band:mid,grid:global_coarse | 1 | 1 | 1 | 0 | 1 | 1 | 1 | 0 | 0 | 1 | golden + determinism + perf |
| s001_baseline.json | golden-s001 | 12 | random | - | timeline,random_init,baseline_no_intervention,compare_weights | 1 | 0 | 0 | 0 | 1 | 1 | 1 | 0 | 0 | 1 | golden |
| s002_species_introduction.json | golden-s002 | 12 | random | introduce_species | timeline,random_init,counterfactual_interventions,intervention:introduce_species,compare_weights | 1 | 0 | 0 | 0 | 1 | 1 | 1 | 0 | 0 | 1 | golden |
| s003_quarantine.json | golden-s003 | 14 | random | quarantine | timeline,random_init,counterfactual_interventions,intervention:quarantine,compare_weights | 1 | 0 | 0 | 0 | 1 | 1 | 1 | 0 | 0 | 1 | golden |
| s004_restoration.json | golden-s004 | 16 | random | restoration | timeline,random_init,counterfactual_interventions,intervention:restoration,compare_weights | 1 | 0 | 0 | 0 | 1 | 1 | 1 | 0 | 0 | 1 | golden |
| s005_corridor_close.json | golden-s005 | 12 | random | corridor_close | timeline,random_init,counterfactual_interventions,intervention:corridor_close,compare_weights | 1 | 0 | 0 | 0 | 1 | 1 | 1 | 0 | 0 | 1 | golden |
| s006_corridor_open_biocontrol.json | golden-s006 | 18 | random | bio_control,corridor_open | timeline,random_init,counterfactual_interventions,intervention:bio_control,intervention:corridor_open,compare_weights | 1 | 0 | 0 | 0 | 1 | 1 | 1 | 0 | 0 | 1 | golden |
| s007_climate_shock.json | golden-s007 | 12 | random | climate_shock | timeline,random_init,counterfactual_interventions,intervention:climate_shock,compare_weights | 1 | 0 | 0 | 0 | 1 | 1 | 1 | 0 | 0 | 1 | golden |
| s008_migration_push_combo.json | golden-s008 | 20 | random | coastal_salinity,migration_push | timeline,random_init,counterfactual_interventions,intervention:coastal_salinity,intervention:migration_push,compare_weights | 1 | 0 | 0 | 0 | 1 | 1 | 1 | 0 | 0 | 1 | golden |
| s009_all2300_global_mid.json | golden-s009-all2300-mid | 240 | random | climate_shock,migration_push,restoration | timeline,long_horizon,random_init,counterfactual_interventions,intervention:climate_shock,intervention:migration_push,intervention:restoration,compare_weights | 1 | 0 | 0 | 0 | 1 | 1 | 1 | 0 | 0 | 1 | golden + determinism + perf |
