# Tools Module

This module provides the execution boundary between the agent and professional bioinformatics tooling.

## Core objects

- `ToolExecutionRequest`
- `ToolExecutionResult`
- `RemoteExecutionProvider`
- `RemoteJobRequest`
- `RemoteJobHandle`

## Required interfaces

- `invoke_tool(tool_request)`
  - Route the request to the correct executor.

- `invoke_local_tool(tool_request)`
  - Run a tool in the local environment.

- `invoke_remote_tool(tool_request)`
  - Submit the tool to a remote service or job runner.

- `poll_job(job_id)`
  - Fetch status and outputs for a remote job.

- `cancel_job(job_id)`
  - Stop a running remote job if supported.

- `normalize_outputs(raw_outputs)`
  - Convert tool-native outputs to OncoClaw evidence records.

## Execution rule

Heavy bioinformatics tools are `remote-first` by default on the current `32GB Windows` workstation.

