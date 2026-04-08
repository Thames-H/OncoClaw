from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Dict, List
import json


def _utc_now() -> str:
    return datetime.now(timezone.utc).isoformat()


@dataclass(frozen=True)
class StepSummary:
    capability_id: str
    step_no: int
    title: str
    status: str
    execution_mode: str
    dependencies: List[str]


class ReportEngine:
    def build_report_model(self, manifest: Dict, state: Dict) -> Dict:
        plan = manifest.get("execution_plan", [])
        summaries = [
            StepSummary(
                capability_id=item.get("capability_id", ""),
                step_no=int(item.get("step_no", 0)),
                title=item.get("title", ""),
                status=item.get("status", "unknown"),
                execution_mode=item.get("execution_mode", "unknown"),
                dependencies=item.get("dependencies", []),
            )
            for item in plan
        ]
        counts: Dict[str, int] = {}
        for s in summaries:
            counts[s.status] = counts.get(s.status, 0) + 1

        return {
            "generated_at": _utc_now(),
            "run_id": manifest.get("run_id"),
            "sop_source": manifest.get("sop_source"),
            "summary_counts": counts,
            "step_summaries": [s.__dict__ for s in summaries],
            "evidence_count": len(manifest.get("evidence", [])),
            "artifact_count": len(manifest.get("artifacts", [])),
            "step_status": state.get("step_status", {}),
        }

    def render_markdown(self, report_model: Dict) -> str:
        lines = []
        lines.append("# OncoClaw Final Report")
        lines.append("")
        lines.append(f"- Generated At: {report_model.get('generated_at')}")
        lines.append(f"- Run ID: {report_model.get('run_id')}")
        lines.append(f"- SOP Source: {report_model.get('sop_source')}")
        lines.append("")
        lines.append("## Run Summary")
        counts = report_model.get("summary_counts", {})
        if counts:
            for key in sorted(counts.keys()):
                lines.append(f"- {key}: {counts[key]}")
        else:
            lines.append("- No step summary available")
        lines.append(f"- Evidence Records: {report_model.get('evidence_count', 0)}")
        lines.append(f"- Artifacts: {report_model.get('artifact_count', 0)}")
        lines.append("")
        lines.append("## Step Details")
        for step in sorted(report_model.get("step_summaries", []), key=lambda x: x.get("step_no", 0)):
            deps = ", ".join(step.get("dependencies", [])) or "none"
            lines.append(f"### Step {step.get('step_no')}: {step.get('title')}")
            lines.append(f"- Capability: {step.get('capability_id')}")
            lines.append(f"- Status: {step.get('status')}")
            lines.append(f"- Execution Mode: {step.get('execution_mode')}")
            lines.append(f"- Dependencies: {deps}")
            lines.append("")
        return "\n".join(lines).strip() + "\n"

    def write_report_files(self, run_dir: Path, report_model: Dict) -> Dict[str, str]:
        report_dir = run_dir / "report"
        report_dir.mkdir(parents=True, exist_ok=True)

        md_path = report_dir / "final_report.md"
        md_path.write_text(self.render_markdown(report_model), encoding="utf-8")

        json_path = report_dir / "final_report.json"
        json_path.write_text(json.dumps(report_model, indent=2, ensure_ascii=False), encoding="utf-8")

        return {
            "markdown": str(md_path),
            "json": str(json_path),
        }

