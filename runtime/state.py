from __future__ import annotations

from dataclasses import asdict, dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Dict, List
import json

from OncoClaw.capabilities.registry import CapabilitySpec


def _utc_now() -> str:
    return datetime.now(timezone.utc).isoformat()


@dataclass
class RunState:
    run_id: str
    created_at: str
    sop_source: str
    capabilities: List[str]
    step_status: Dict[str, str]


class RunStateStore:
    def __init__(self, root_dir: str) -> None:
        self.root = Path(root_dir)
        self.root.mkdir(parents=True, exist_ok=True)

    def create_run(
        self,
        run_id: str,
        sop_source: str,
        specs: List[CapabilitySpec],
    ) -> Path:
        run_dir = self.root / run_id
        run_dir.mkdir(parents=True, exist_ok=True)
        state = RunState(
            run_id=run_id,
            created_at=_utc_now(),
            sop_source=sop_source,
            capabilities=[s.capability_id for s in specs],
            step_status={s.capability_id: "planned" for s in specs},
        )
        state_path = run_dir / "status.json"
        state_path.write_text(json.dumps(asdict(state), indent=2, ensure_ascii=False), encoding="utf-8")
        return run_dir

    def write_manifest(self, run_dir: Path, manifest: Dict) -> Path:
        manifest_path = run_dir / "manifest.json"
        manifest_path.write_text(json.dumps(manifest, indent=2, ensure_ascii=False), encoding="utf-8")
        return manifest_path

    @staticmethod
    def load_json(path: Path) -> Dict:
        return json.loads(path.read_text(encoding="utf-8"))

    @staticmethod
    def save_json(path: Path, payload: Dict) -> None:
        path.write_text(json.dumps(payload, indent=2, ensure_ascii=False), encoding="utf-8")

    def load_state(self, run_dir: Path) -> Dict:
        return self.load_json(run_dir / "status.json")

    def save_state(self, run_dir: Path, state: Dict) -> None:
        self.save_json(run_dir / "status.json", state)

    def load_manifest(self, run_dir: Path) -> Dict:
        return self.load_json(run_dir / "manifest.json")

    def save_manifest(self, run_dir: Path, manifest: Dict) -> None:
        self.save_json(run_dir / "manifest.json", manifest)
