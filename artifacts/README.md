# Artifacts Module

This module stores evidence, manifests, provenance, and validation outcomes.

## Core objects

- `EvidenceRecord`
- `ArtifactRecord`
- `CommandRecord`
- `ToolInvocationRecord`
- `ValidationRecord`

## Required interfaces

- `store_artifact(artifact_record)`
- `store_log(command_record)`
- `store_validation(validation_record)`
- `query_artifacts(run_id, filters)`

## Evidence rule

No step should be considered complete unless its outputs and validation records are present in the artifact store.

