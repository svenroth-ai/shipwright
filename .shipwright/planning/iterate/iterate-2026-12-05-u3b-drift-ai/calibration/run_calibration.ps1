# The calibration run of the drift reviewer (U3b): real Sonnet calls on the U3a fixtures. Usage: pwsh run_calibration.ps1 <out-dir>
# Shipwright set: criteria from the fixture, capabilities and non-goals from the real confirmed intent.md. Every other set: fixture intent.
param([Parameter(Mandatory)][string]$Out)
$fx = 'shared/scripts/tests/fixtures/ac_drift'; $t = 'shared/scripts/tools/ac_drift_review.py'; $ij = "$fx/intent_fixture.json"
New-Item -ItemType Directory -Force $Out | Out-Null
uv run $t --project-root . --catalog-file $fx/shipwright_catalog.md --fr FR-01.01 --fr FR-01.02 --fr FR-01.03 --fr FR-01.04 --fr FR-01.05 --fr FR-01.06 --fr FR-01.07 --fr FR-01.08 --fr FR-01.09 --evidence $Out/shipwright_catalog.json
uv run $t --project-root . --catalog-file $fx/terse_coherent.md --intent-json $ij --intent-key shipwright_catalog --fr FR-08.01 --fr FR-08.02 --fr FR-08.03 --evidence $Out/terse_coherent.json
uv run $t --project-root . --catalog-file $fx/webui_seeded.md --intent-json $ij --intent-key webui_seeded --fr FR-01.04 --fr FR-01.29 --evidence $Out/webui_seeded.json
uv run $t --project-root . --catalog-file $fx/webui_themed.md --intent-json $ij --intent-key webui_themed --fr FR-01.04 --fr FR-01.28 --evidence $Out/webui_themed.json
uv run $t --project-root . --catalog-file $fx/leadwright_seeded.md --intent-json $ij --intent-key leadwright_seeded --fr FR-07.02 --fr FR-07.14 --evidence $Out/leadwright_seeded.json
uv run $t --project-root . --catalog-file $fx/leadwright_themed.md --intent-json $ij --intent-key leadwright_themed --fr FR-07.02 --fr FR-07.19 --evidence $Out/leadwright_themed.json
uv run $t --project-root . --catalog-file $fx/adversarial.md --intent-json $ij --intent-key shipwright_catalog --fr FR-09.01 --fr FR-09.02 --evidence $Out/adversarial.json
