# API Module

This module defines the API surface for OncoClaw.

## OpenAI-compatible endpoints

- `POST /v1/chat/completions`
- `POST /v1/responses`

## OncoClaw-native endpoints

- `POST /v1/runs`
- `GET /v1/runs/{run_id}`
- `GET /v1/runs/{run_id}/steps`
- `POST /v1/runs/{run_id}/continue`
- `POST /v1/runs/{run_id}/cancel`
- `GET /v1/runs/{run_id}/report`
- `GET /v1/runs/{run_id}/artifacts`
- `POST /v1/tools/execute`

## Required request/response models

- `RunCreateRequest`
- `RunStatusResponse`
- `CapabilityExecutionRequest`
- `ToolExecutionRequest`
- `ReportResponse`

## Phase 1 outcome

Phase 1 only defines the contract. Real server implementation comes later.

## Implementation Guide

For the concrete remote HTTP format expected by current OncoClaw runtime, see:

- [REMOTE_API_IMPLEMENTATION_GUIDE.md](/F:/fd_ghc/OncoClaw/api/REMOTE_API_IMPLEMENTATION_GUIDE.md)
- [REMOTE_API_CONTRACT.json](/F:/fd_ghc/OncoClaw/api/REMOTE_API_CONTRACT.json)
