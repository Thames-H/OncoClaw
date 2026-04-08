from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timezone
from typing import Dict, List, Optional

from OncoClaw.capabilities.registry import CapabilitySpec
from OncoClaw.tools.llm_provider import LLMExecutionProvider
from OncoClaw.tools.remote_provider import RemoteExecutionProvider


def _utc_now() -> str:
    return datetime.now(timezone.utc).isoformat()


@dataclass(frozen=True)
class ToolExecutionResult:
    capability_id: str
    status: str
    execution_mode: str
    started_at: str
    finished_at: str
    outputs: List[str]
    logs: List[str]
    job_id: Optional[str] = None
    remote_endpoint: Optional[str] = None


class ToolGateway:
    """Phase-1 gateway using a mock remote executor."""

    def __init__(
        self,
        execution_backend: str = "mock",
        remote_provider: Optional[RemoteExecutionProvider] = None,
        llm_provider: Optional[LLMExecutionProvider] = None,
        poll_interval_seconds: int = 5,
        max_wait_seconds: int = 1800,
    ) -> None:
        self.execution_backend = execution_backend
        self.remote_provider = remote_provider
        self.llm_provider = llm_provider
        self.poll_interval_seconds = poll_interval_seconds
        self.max_wait_seconds = max_wait_seconds

    def invoke_capability(
        self,
        spec: CapabilitySpec,
        run_id: str,
        run_dir: str,
    ) -> ToolExecutionResult:
        if self.execution_backend == "remote_http":
            return self._invoke_remote_http(spec=spec, run_id=run_id, run_dir=run_dir)
        if self.execution_backend == "llm_http":
            return self._invoke_llm_http(spec=spec, run_id=run_id, run_dir=run_dir)
        return self._invoke_mock(spec=spec, run_id=run_id, run_dir=run_dir)

    def _invoke_mock(
        self,
        spec: CapabilitySpec,
        run_id: str,
        run_dir: str,
    ) -> ToolExecutionResult:
        started = _utc_now()
        if spec.execution_mode in {"remote_only", "remote_preferred", "hybrid"}:
            mode = "remote_mock"
        else:
            mode = "local_mock"

        # Mock outputs are deterministic placeholders for phase-1 execution wiring.
        outputs = [f"{run_dir}/{spec.capability_id}/result.mock.json"]
        logs = [
            f"run_id={run_id}",
            f"capability={spec.capability_id}",
            f"mode={mode}",
            "note=phase1-mock-execution",
        ]
        finished = _utc_now()
        return ToolExecutionResult(
            capability_id=spec.capability_id,
            status="completed",
            execution_mode=mode,
            started_at=started,
            finished_at=finished,
            outputs=outputs,
            logs=logs,
        )

    def _invoke_remote_http(
        self,
        spec: CapabilitySpec,
        run_id: str,
        run_dir: str,
    ) -> ToolExecutionResult:
        if self.remote_provider is None:
            raise RuntimeError("remote_http backend requires a configured remote provider")

        started = _utc_now()
        submit_payload = {
            "run_id": run_id,
            "capability_id": spec.capability_id,
            "step_no": spec.step_no,
            "title": spec.title,
            "execution_mode": spec.execution_mode,
            "run_dir": run_dir,
        }
        submit_job = self.remote_provider.submit_job(submit_payload)
        final_job = self.remote_provider.wait_job(
            job_id=submit_job.job_id,
            poll_interval_seconds=self.poll_interval_seconds,
            max_wait_seconds=self.max_wait_seconds,
        )
        finished = _utc_now()

        raw = final_job.raw
        outputs = raw.get("outputs", [])
        logs = raw.get("logs", [])
        status = final_job.status
        if status == "completed" and not isinstance(outputs, list):
            outputs = []
        if not isinstance(logs, list):
            logs = [str(logs)]

        return ToolExecutionResult(
            capability_id=spec.capability_id,
            status=status,
            execution_mode="remote_http",
            started_at=started,
            finished_at=finished,
            outputs=outputs,
            logs=logs,
            job_id=final_job.job_id,
            remote_endpoint=self.remote_provider.endpoint,
        )

    def _invoke_llm_http(
        self,
        spec: CapabilitySpec,
        run_id: str,
        run_dir: str,
    ) -> ToolExecutionResult:
        if self.llm_provider is None:
            raise RuntimeError("llm_http backend requires a configured llm provider")

        started = _utc_now()
        payload = {
            "run_id": run_id,
            "capability_id": spec.capability_id,
            "step_no": spec.step_no,
            "title": spec.title,
            "execution_mode": spec.execution_mode,
            "run_dir": run_dir,
        }
        resp = self.llm_provider.execute_capability(payload)
        finished = _utc_now()
        outputs = resp.outputs or [f"{run_dir}/{spec.capability_id}/result.llm.json"]
        logs = resp.logs or ["llm_execution_completed"]
        return ToolExecutionResult(
            capability_id=spec.capability_id,
            status=resp.status,
            execution_mode="llm_http",
            started_at=started,
            finished_at=finished,
            outputs=outputs,
            logs=logs,
            remote_endpoint=self.llm_provider.endpoint,
        )

    @staticmethod
    def to_evidence_dict(result: ToolExecutionResult) -> Dict:
        payload = {
            "capability_id": result.capability_id,
            "status": result.status,
            "execution_mode": result.execution_mode,
            "started_at": result.started_at,
            "finished_at": result.finished_at,
            "outputs": result.outputs,
            "logs": result.logs,
        }
        if result.job_id:
            payload["job_id"] = result.job_id
        if result.remote_endpoint:
            payload["remote_endpoint"] = result.remote_endpoint
        return payload
