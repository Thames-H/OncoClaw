# OncoClaw Demo (LLM-Backed)

## Quick Start (Windows PowerShell)

From workspace root:

```powershell
cd F:\fd_ghc
$env:ONCOCLAW_LLM_API_KEY="sk-xxxxx"
powershell -ExecutionPolicy Bypass -File .\OncoClaw\demo\run_demo.ps1
```

Optional explicit parameters:

```powershell
powershell -ExecutionPolicy Bypass -File .\OncoClaw\demo\run_demo.ps1 `
  -RunId demo_teacher `
  -ApiKey "sk-xxxxx" `
  -BaseUrl "https://dashscope.aliyuncs.com/compatible-mode/v1" `
  -Model "qwen3.6-plus"
```

## What You Will See

- `OncoClaw/runs/<run_id>/status.json`
- `OncoClaw/runs/<run_id>/manifest.json`
- `OncoClaw/runs/<run_id>/report/final_report.md`
- `OncoClaw/runs/<run_id>/report/final_report.json`

## Notes

- This demo executes capabilities through an OpenAI-compatible LLM endpoint.
- Capability order and dependency graph are fixed by SOP compilation.
- This is an execution demo, not yet real tool orchestration for Cell Ranger/Clair3/JAFFAL.
