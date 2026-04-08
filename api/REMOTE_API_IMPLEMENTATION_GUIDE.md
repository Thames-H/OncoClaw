# Remote API Implementation Guide (OncoClaw)

This guide defines the required remote API format for `OncoClaw` when using:

- `python -m OncoClaw.cli.main run --execute --execution-backend remote_http`

It is intended for another Codex instance or engineer implementing remote tool runners so they are compatible with the current OncoClaw runtime.

## 1. Compatibility Target

Current client implementation:

- [remote_provider.py](/F:/fd_ghc/OncoClaw/tools/remote_provider.py)
- [gateway.py](/F:/fd_ghc/OncoClaw/tools/gateway.py)
- [main.py](/F:/fd_ghc/OncoClaw/cli/main.py)

Machine-readable contract:

- [REMOTE_API_CONTRACT.json](/F:/fd_ghc/OncoClaw/api/REMOTE_API_CONTRACT.json)

The remote service **must** provide these endpoints:

- `POST {base}/jobs`
- `GET {base}/jobs/{job_id}`

If these two endpoints satisfy this document, OncoClaw can run without code changes.

## 2. Endpoint Contract

### 2.1 `POST /jobs` (submit)

Request body (from OncoClaw):

```json
{
  "run_id": "run_20260405_001",
  "capability_id": "step1_preprocess_qc",
  "step_no": 1,
  "title": "Step 1: NGS/ONT preprocessing and QC",
  "execution_mode": "remote_only",
  "run_dir": "OncoClaw/runs/run_20260405_001"
}
```

Required response fields:

```json
{
  "job_id": "job_abc123",
  "status": "submitted"
}
```

Allowed initial status:

- `submitted`
- `running`
- `completed`
- `failed`
- `cancelled`

### 2.2 `GET /jobs/{job_id}` (poll)

Required response fields:

```json
{
  "job_id": "job_abc123",
  "status": "running"
}
```

When terminal:

```json
{
  "job_id": "job_abc123",
  "status": "completed",
  "outputs": [
    "/remote/path/step1/result.json",
    "/remote/path/step1/metrics.tsv"
  ],
  "logs": [
    "cellranger count started",
    "cellranger count finished"
  ]
}
```

Failure example:

```json
{
  "job_id": "job_abc123",
  "status": "failed",
  "outputs": [],
  "logs": [
    "stderr: out of memory"
  ],
  "error": "Cell Ranger exited with code 137"
}
```

## 3. Status Machine

OncoClaw waits until status is terminal.

Terminal statuses:

- `completed`
- `failed`
- `cancelled`

Non-terminal statuses:

- `submitted`
- `running`

Any unknown status should be avoided. Use only the values above.

## 4. Auth Format

If `--remote-api-key` is provided, OncoClaw sends:

```http
Authorization: Bearer <token>
```

The remote server should accept this header format.

## 5. Field Rules

- `job_id`: required, string, stable.
- `status`: required, string, one of allowed values.
- `outputs`: optional but recommended, must be a JSON array if present.
- `logs`: optional but recommended, must be a JSON array if present.
- Additional fields are allowed and ignored by current client.

## 6. Recommended Mapping from Capability to Real Tools

The remote service should map `capability_id` to actual bioinformatics workflows.

Suggested mapping:

- `step1_preprocess_qc`
  - NGS: Cell Ranger
  - ONT: NanoPlot/NanoQC + filtering
- `step2_cb_umi_assignment`
  - SiCeLoRe / BLAZE
- `step3_alignment_consensus`
  - minimap2 + SPOA/abPOA
- `step4_tumor_cell_identification`
  - Seurat/Scanpy + CopyKAT/inferCNV
- `step5_somatic_variants`
  - Clair3/Longshot + tumor-specific filtering
- `step6_gene_fusion`
  - JAFFAL/LongGF
- `step7_isoform_splicing`
  - IsoQuant/SQANTI3

## 7. Minimal Server Skeleton (FastAPI Example)

```python
from fastapi import FastAPI, HTTPException
from pydantic import BaseModel
from typing import Dict, List, Optional
import uuid

app = FastAPI()
jobs: Dict[str, Dict] = {}

class JobSubmit(BaseModel):
    run_id: str
    capability_id: str
    step_no: int
    title: str
    execution_mode: str
    run_dir: str

@app.post("/v1/jobs")
def submit_job(req: JobSubmit):
    job_id = f"job_{uuid.uuid4().hex[:10]}"
    jobs[job_id] = {
        "job_id": job_id,
        "status": "submitted",
        "outputs": [],
        "logs": [f"accepted capability={req.capability_id}"]
    }
    # Dispatch async worker here.
    return {"job_id": job_id, "status": "submitted"}

@app.get("/v1/jobs/{job_id}")
def get_job(job_id: str):
    if job_id not in jobs:
        raise HTTPException(status_code=404, detail="job not found")
    return jobs[job_id]
```

If you use `/v1/jobs`, start OncoClaw with:

```bash
python -m OncoClaw.cli.main run --execute \
  --execution-backend remote_http \
  --remote-endpoint http://<host>:<port>/v1
```

## 8. Adapter Checklist for Another Codex Instance

Use this as an implementation checklist:

1. Add `POST /jobs` and return `job_id` + `status`.
2. Add `GET /jobs/{job_id}` and return status transitions.
3. Ensure status values are exactly in the allowed set.
4. Return `outputs` and `logs` as arrays.
5. Implement capability routing by `capability_id`.
6. Make tool runners write deterministic output paths.
7. Preserve raw stderr/stdout into `logs`.
8. On failure, set `status=failed` and include an `error` field.
9. Validate with:
   - mock happy path
   - tool failure path
   - timeout path
10. Run end-to-end:
   - `--execution-backend remote_http`
   - real endpoint
   - verify manifest evidence includes remote fields.

## 9. Common Mismatches to Avoid

- Returning `id` instead of `job_id`.
- Returning `state` instead of `status`.
- Returning `outputs` as object/string instead of array.
- Using non-terminal custom states that never end.
- Returning HTTP 200 with malformed JSON.
- Omitting `job_id` in submit response.
