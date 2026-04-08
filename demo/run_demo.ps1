param(
  [string]$RunId = "demo_" + (Get-Date -Format "yyyyMMdd_HHmmss"),
  [string]$SopPath = "src/reference/sop_data_req.md",
  [string]$OutputRoot = "OncoClaw/runs",
  [string]$BaseUrl = "https://dashscope.aliyuncs.com/compatible-mode/v1",
  [string]$Model = "qwen3.6-plus",
  [string]$ApiMode = "chat_completions",
  [string]$ApiKey = "",
  [int]$MaxContinueAttempts = 4
)

$ErrorActionPreference = "Stop"

if (-not $ApiKey) {
  $ApiKey = $env:ONCOCLAW_LLM_API_KEY
}

if (-not $ApiKey) {
  throw "Missing API key. Pass -ApiKey or set ONCOCLAW_LLM_API_KEY."
}

$workspaceRoot = Split-Path -Parent (Split-Path -Parent (Split-Path -Parent $MyInvocation.MyCommand.Path))
Set-Location $workspaceRoot

function Invoke-Step([string]$cmd) {
  Invoke-Expression $cmd
  if ($LASTEXITCODE -ne 0) {
    throw "Command failed (exit $LASTEXITCODE): $cmd"
  }
}

function Get-RunStatus([string]$root, [string]$runId) {
  $p = Join-Path $workspaceRoot "$root/$runId/status.json"
  if (-not (Test-Path $p)) { return $null }
  return Get-Content -LiteralPath $p -Raw | ConvertFrom-Json
}

function Get-ResumeCapability([object]$statusObj) {
  if ($null -eq $statusObj) { return $null }
  $step = $statusObj.step_status.PSObject.Properties | Where-Object { $_.Value -eq 'failed' } | Select-Object -First 1
  if ($step) { return $step.Name }
  $step = $statusObj.step_status.PSObject.Properties | Where-Object { $_.Value -eq 'planned' } | Select-Object -First 1
  if ($step) { return $step.Name }
  $step = $statusObj.step_status.PSObject.Properties | Where-Object { $_.Value -eq 'blocked' } | Select-Object -First 1
  if ($step) { return $step.Name }
  return $null
}

Write-Host "[1/3] Running demo with LLM backend..."
Invoke-Step "python -m OncoClaw.cli.main run --sop `"$SopPath`" --run-id `"$RunId`" --output-root `"$OutputRoot`" --execute --execution-backend llm_http --llm-endpoint `"$BaseUrl`" --llm-api-key `"$ApiKey`" --llm-model `"$Model`" --llm-api-mode `"$ApiMode`""

Write-Host "[2/3] Inspecting run status..."
Invoke-Step "python -m OncoClaw.cli.main inspect --run-id `"$RunId`" --output-root `"$OutputRoot`""

for ($i = 1; $i -le $MaxContinueAttempts; $i++) {
  $st = Get-RunStatus -root $OutputRoot -runId $RunId
  $resume = Get-ResumeCapability -statusObj $st
  if (-not $resume) { break }
  Write-Host "[retry $i/$MaxContinueAttempts] Resuming from: $resume"
  Invoke-Step "python -m OncoClaw.cli.main continue --run-id `"$RunId`" --output-root `"$OutputRoot`" --from-capability `"$resume`" --execution-backend llm_http --llm-endpoint `"$BaseUrl`" --llm-api-key `"$ApiKey`" --llm-model `"$Model`" --llm-api-mode `"$ApiMode`""
}

Write-Host "[2b/3] Final status..."
Invoke-Step "python -m OncoClaw.cli.main inspect --run-id `"$RunId`" --output-root `"$OutputRoot`""

Write-Host "[3/3] Generating report..."
Invoke-Step "python -m OncoClaw.cli.main report --run-id `"$RunId`" --output-root `"$OutputRoot`""

$report = Join-Path $workspaceRoot "$OutputRoot/$RunId/report/final_report.md"
Write-Host "Demo completed. Report: $report"
