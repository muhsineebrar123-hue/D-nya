Param(
    [Parameter(Mandatory = $true)]
    [string]$RunId,
    [string]$ScenarioSpec = "examples/scenario_spec.json",
    [string]$InterventionCatalog = "examples/intervention_catalog.json",
    [switch]$SkipRunManifest
)

$ErrorActionPreference = "Stop"
$ProjectRoot = Split-Path -Parent $PSScriptRoot
$env:PYTHONPATH = "$ProjectRoot/src"

python -m world_twin.data_pipeline.normalize --run-id $RunId --raw-root "$ProjectRoot/data/raw" --processed-root "$ProjectRoot/data/processed"

if (-not $SkipRunManifest) {
  $scenarioSpecPath = Join-Path $ProjectRoot $ScenarioSpec
  $interventionCatalogPath = Join-Path $ProjectRoot $InterventionCatalog
  python "$ProjectRoot/scripts/generate_run_manifest.py" `
    --run-id $RunId `
    --raw-root "$ProjectRoot/data/raw" `
    --processed-root "$ProjectRoot/data/processed" `
    --runs-root "$ProjectRoot/runs" `
    --scenario-spec "$scenarioSpecPath" `
    --intervention-catalog "$interventionCatalogPath"
}
