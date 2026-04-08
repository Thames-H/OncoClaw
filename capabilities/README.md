# Capabilities Module

This module defines the executable units that the agent can invoke.

## Core objects

- `CapabilitySpec`
- `CapabilityInputSchema`
- `CapabilityOutputSchema`
- `CapabilityExecutionPolicy`
- `CapabilityResult`

## Required interfaces

- `register_capability(capability_spec)`
  - Add a capability to the registry.

- `resolve_capability(capability_id)`
  - Return the canonical definition for the capability.

- `list_available_capabilities(run_context)`
  - Return the currently executable capabilities based on the run state.

- `resolve_tool_candidates(capability_id)`
  - Return local and remote tool options for the capability.

## Execution policy

Each capability must declare one of:

- `remote_only`
- `local_only`
- `remote_preferred`
- `local_preferred`
- `hybrid`

Phase 1 should define these contracts for all SOP steps and sub-capabilities.

