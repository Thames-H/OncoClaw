from __future__ import annotations

from dataclasses import dataclass
from typing import Dict, List

from OncoClaw.capabilities.registry import CapabilitySpec


@dataclass(frozen=True)
class GuardCheckResult:
    ok: bool
    missing_dependencies: List[str]
    message: str


def check_preconditions(
    spec: CapabilitySpec,
    step_status: Dict[str, str],
) -> GuardCheckResult:
    missing = [d for d in spec.dependencies if step_status.get(d) != "completed"]
    if missing:
        return GuardCheckResult(
            ok=False,
            missing_dependencies=missing,
            message=f"{spec.capability_id} blocked; missing completed deps: {missing}",
        )
    return GuardCheckResult(ok=True, missing_dependencies=[], message="ok")
