# OncoClaw

`OncoClaw` is a SOP-driven adaptation layer built on top of `GenericAgent`.

Its purpose is to:

- load an oncology SOP as the single source of truth
- compile `Step 1-7` into executable capabilities
- let the agent choose tools and write glue code
- prevent the agent from drifting away from SOP contracts
- route heavy bioinformatics tools to remote execution providers
- generate evidence-backed final reports

## Relationship to GenericAgent

`GenericAgent` remains the runtime foundation.

`OncoClaw` adds:

- SOP loading and compilation
- capability registry
- SOP guard
- tool gateway for local and remote execution
- run state, evidence, and reporting models

Phase 1 is intentionally non-invasive:

- do not fork the GA loop yet
- do not rewrite GA tool primitives yet
- do add a sibling architecture that can wrap and constrain GA behavior

## Phase 1 Scope

Included:

- architecture scaffold
- contract documentation
- adaptation boundary definition

Excluded:

- full production API server
- real remote HPC execution
- real end-to-end Cell Ranger / Clair3 / JAFFAL orchestration

## Module Map

- `sop/`: SOP loading, parsing, compilation, and guard logic
- `agent/`: runtime bridge from GenericAgent into OncoClaw orchestration
- `capabilities/`: capability registry, contracts, and execution policy
- `tools/`: local and remote tool gateway plus adapters
- `runtime/`: run state and checkpoint model
- `artifacts/`: evidence, manifest, and provenance model
- `reports/`: final report generation
- `api/`: OpenAI-compatible and OncoClaw-native API contracts
- `cli/`: command-line entrypoints
- `config/`: model, environment, and execution configuration

## Next Milestones

1. Implement `sop_loader` and compile `sop_data_req.md` into `CapabilitySpec`.
2. Implement `capability_registry` and register `Step 1-7` capabilities.
3. Implement `sop_guard` to validate dependencies and completion rules.
4. Implement `tool_gateway` with a `remote-first` policy for heavy bioinformatics tools.
5. Integrate with `GenericAgent` so a run can be started and an executable run plan can be emitted.

## Current Status (Updated)

Implemented:

- SOP loading and Step 1-7 capability compilation.
- Run state and manifest persistence.
- CLI commands:
  - `run`
  - `continue`
  - `inspect`
  - `report`
- Report engine outputs:
  - `report/final_report.md`
  - `report/final_report.json`
- OpenAI-compatible API entrypoints (minimal server):
  - `POST /v1/chat/completions`
  - `POST /v1/responses`
- OncoClaw run API entrypoints:
  - `POST /v1/runs`
  - `GET /v1/runs/{run_id}`
  - `GET /v1/runs/{run_id}/report`

Remaining major work:

- Real remote tool orchestration by capability (currently mock/contract-ready path exists).
- Full GenericAgent runtime bridge (`agent_runtime`) beyond CLI orchestration.
- Strong output semantic validation against real tool outputs.

## LLM-Backed Execution (New)

`OncoClaw` now supports an OpenAI-compatible LLM execution backend:

- `--execution-backend llm_http`

Default config file:

- `OncoClaw/config/llm_config.json`

Expected config shape:

```json
{
  "base_url": "https://<host>/v1",
  "api_key": "sk-...",
  "model": "your-model-name",
  "api_mode": "chat_completions"
}
```

Run example:

```bash
python -m OncoClaw.cli.main run \
  --sop src/reference/sop_data_req.md \
  --run-id demo_llm_001 \
  --output-root OncoClaw/runs \
  --execute \
  --execution-backend llm_http
```

Windows one-click demo script:

```powershell
$env:ONCOCLAW_LLM_API_KEY="sk-xxxxx"
powershell -ExecutionPolicy Bypass -File .\OncoClaw\demo\run_demo.ps1
```

Security note:

- Keep real keys in environment variables or local untracked files.
- Do not commit real API keys in `config/*.json`.
