# SOP Module

This module is responsible for turning the source SOP document into executable constraints.

## Core objects

- `SopDocument`: the parsed SOP source
- `SopStep`: one step from the SOP
- `SopConstraint`: normalized dependency, input, output, or completion rule

## Required interfaces

- `load_sop(sop_source)`
  - Read the SOP from markdown, text, or API source.

- `parse_steps(sop_document)`
  - Extract `Step 1-7` and normalize titles, inputs, outputs, and expected results.

- `compile_capabilities(sop_document)`
  - Convert SOP steps into `CapabilitySpec` objects.

- `check_preconditions(capability_id, run_context)`
  - Ensure required upstream artifacts and metadata exist before execution.

- `validate_outputs(capability_id, capability_result)`
  - Ensure the result satisfies SOP-defined completion rules.

## Phase 1 outcome

Phase 1 should compile [sop_data_req.md](/F:/fd_ghc/src/reference/sop_data_req.md) into a capability graph without executing real tools yet.

