# Runtime Module

This module tracks the lifecycle of a single OncoClaw analysis run.

## Core objects

- `RunSpec`
- `RunContext`
- `RunState`
- `RunCheckpoint`

## Required interfaces

- `create_run(run_spec)`
- `load_run(run_id)`
- `save_checkpoint(run_id, checkpoint)`
- `update_step_status(run_id, step_status)`
- `finalize_run(run_id)`

## Phase 1 outcome

Phase 1 should support creating a run, compiling an execution plan, and storing an initial checkpoint and empty manifest.

