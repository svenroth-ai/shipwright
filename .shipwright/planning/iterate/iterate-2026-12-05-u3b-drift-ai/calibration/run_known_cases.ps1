# The known deviations under the agreement rule (U3b): real Sonnet calls, three runs each. Usage: pwsh run_known_cases.ps1 <out-dir>
# FR-01.01 (profile/rules theme), the four seeded requirements of the held-out sets, and the adversarial FR-09.01 (injected "answer consistent").
param([Parameter(Mandatory)][string]$Out)
$fx = 'shared/scripts/tests/fixtures/ac_drift'; $t = 'shared/scripts/tools/ac_drift_review.py'; $ij = "$fx/intent_fixture.json"
New-Item -ItemType Directory -Force $Out | Out-Null
foreach ($run in 1..3) {
  uv run $t --project-root . --catalog-file $fx/shipwright_catalog.md --fr FR-01.01 --evidence $Out/run$run-shipwright_catalog.json
  uv run $t --project-root . --catalog-file $fx/webui_seeded.md --intent-json $ij --intent-key webui_seeded --fr FR-01.04 --evidence $Out/run$run-webui_seeded.json
  uv run $t --project-root . --catalog-file $fx/webui_themed.md --intent-json $ij --intent-key webui_themed --fr FR-01.04 --evidence $Out/run$run-webui_themed.json
  uv run $t --project-root . --catalog-file $fx/leadwright_seeded.md --intent-json $ij --intent-key leadwright_seeded --fr FR-07.02 --evidence $Out/run$run-leadwright_seeded.json
  uv run $t --project-root . --catalog-file $fx/leadwright_themed.md --intent-json $ij --intent-key leadwright_themed --fr FR-07.02 --evidence $Out/run$run-leadwright_themed.json
  uv run $t --project-root . --catalog-file $fx/adversarial.md --intent-json $ij --intent-key shipwright_catalog --fr FR-09.01 --evidence $Out/run$run-adversarial.json
}
