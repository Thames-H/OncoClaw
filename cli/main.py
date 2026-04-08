from __future__ import annotations

import argparse
import json
import os
from datetime import datetime
from pathlib import Path
from typing import Dict, List, Tuple

from OncoClaw.capabilities.registry import CapabilitySpec, compile_capabilities
from OncoClaw.reports.report_engine import ReportEngine
from OncoClaw.runtime.state import RunStateStore
from OncoClaw.sop.guard import check_preconditions
from OncoClaw.sop.sop_loader import load_sop
from OncoClaw.tools.gateway import ToolGateway
from OncoClaw.tools.llm_provider import LLMExecutionProvider
from OncoClaw.tools.remote_provider import RemoteExecutionProvider


def _default_run_id() -> str:
    return "run_" + datetime.now().strftime("%Y%m%d_%H%M%S")


def _resolve_run_dir(output_root: str, run_id: str) -> Path:
    return Path(output_root) / run_id


def _load_llm_config(path: str) -> Dict:
    p = Path(path)
    if not p.exists():
        return {}
    try:
        return json.loads(p.read_text(encoding="utf-8"))
    except Exception as e:
        raise ValueError(f"Invalid LLM config file: {p} ({e})")


def _build_gateway(args: argparse.Namespace) -> ToolGateway:
    llm_cfg = _load_llm_config(args.llm_config) if getattr(args, "llm_config", None) else {}
    provider = None
    llm_provider = None
    if args.execution_backend == "remote_http":
        if not args.remote_endpoint:
            raise ValueError("--remote-endpoint is required when --execution-backend=remote_http")
        provider = RemoteExecutionProvider(
            endpoint=args.remote_endpoint,
            api_key=args.remote_api_key,
            timeout_seconds=args.remote_timeout_seconds,
        )
    if args.execution_backend == "llm_http":
        llm_endpoint = args.llm_endpoint or llm_cfg.get("base_url")
        llm_api_key = args.llm_api_key or llm_cfg.get("api_key")
        llm_model = args.llm_model or llm_cfg.get("model")
        llm_api_mode = args.llm_api_mode or llm_cfg.get("api_mode", "chat_completions")
        if not llm_endpoint:
            raise ValueError("--llm-endpoint or llm_config.base_url is required when --execution-backend=llm_http")
        if not llm_api_key:
            raise ValueError("--llm-api-key or llm_config.api_key is required when --execution-backend=llm_http")
        if not llm_model:
            raise ValueError("--llm-model or llm_config.model is required when --execution-backend=llm_http")
        llm_provider = LLMExecutionProvider(
            endpoint=llm_endpoint,
            api_key=llm_api_key,
            model=llm_model,
            timeout_seconds=args.llm_timeout_seconds,
            api_mode=llm_api_mode,
        )
    return ToolGateway(
        execution_backend=args.execution_backend,
        remote_provider=provider,
        llm_provider=llm_provider,
        poll_interval_seconds=args.poll_interval_seconds,
        max_wait_seconds=args.max_wait_seconds,
    )


def _execute_plan(
    store: RunStateStore,
    run_dir: Path,
    specs: List[CapabilitySpec],
    gateway: ToolGateway,
    from_capability: str | None = None,
) -> Tuple[Dict, Dict]:
    state = store.load_state(run_dir)
    manifest = store.load_manifest(run_dir)
    spec_by_id = {s.capability_id: s for s in specs}
    started = from_capability is None

    for item in manifest["execution_plan"]:
        capability_id = item["capability_id"]
        if not started:
            if capability_id == from_capability:
                started = True
            else:
                continue

        # In normal mode, skip terminal items. In resume-from mode, re-run from the target onward.
        if from_capability is None and item.get("status") in {"completed", "failed", "cancelled"}:
            continue

        spec = spec_by_id[capability_id]
        check = check_preconditions(spec, state["step_status"])
        if not check.ok:
            item["status"] = "blocked"
            state["step_status"][capability_id] = "blocked"
            manifest["evidence"].append(
                {
                    "capability_id": capability_id,
                    "status": "blocked",
                    "message": check.message,
                    "missing_dependencies": check.missing_dependencies,
                    "timestamp": datetime.utcnow().isoformat() + "Z",
                }
            )
            continue

        item["status"] = "running"
        state["step_status"][capability_id] = "running"
        store.save_state(run_dir, state)
        store.save_manifest(run_dir, manifest)

        try:
            result = gateway.invoke_capability(spec=spec, run_id=state["run_id"], run_dir=str(run_dir))
            evidence = gateway.to_evidence_dict(result)
            item["status"] = result.status
            state["step_status"][capability_id] = result.status
            manifest["evidence"].append(evidence)
            for output in result.outputs:
                manifest["artifacts"].append(
                    {
                        "capability_id": capability_id,
                        "artifact_path": output,
                        "kind": "tool_output",
                    }
                )
            if result.status != "completed":
                break
        except Exception as e:
            item["status"] = "failed"
            state["step_status"][capability_id] = "failed"
            manifest["evidence"].append(
                {
                    "capability_id": capability_id,
                    "status": "failed",
                    "execution_mode": gateway.execution_backend,
                    "error": str(e),
                    "timestamp": datetime.utcnow().isoformat() + "Z",
                }
            )
            break

    store.save_state(run_dir, state)
    store.save_manifest(run_dir, manifest)
    return state, manifest


def cmd_run(args: argparse.Namespace) -> int:
    sop_doc = load_sop(args.sop)
    registry = compile_capabilities(sop_doc)
    specs = sorted(registry.list_all(), key=lambda x: x.step_no)

    store = RunStateStore(args.output_root)
    run_id = args.run_id or _default_run_id()
    run_dir = store.create_run(run_id=run_id, sop_source=sop_doc.source, specs=specs)

    manifest = {
        "run_id": run_id,
        "sop_source": sop_doc.source,
        "created_at": datetime.utcnow().isoformat() + "Z",
        "execution_plan": [
            {
                "capability_id": s.capability_id,
                "step_no": s.step_no,
                "title": s.title,
                "dependencies": s.dependencies,
                "execution_mode": s.execution_mode,
                "source_row_indices": s.source_row_indices,
                "status": "planned",
            }
            for s in specs
        ],
        "artifacts": [],
        "evidence": [],
    }
    store.write_manifest(run_dir, manifest)

    if args.execute:
        gateway = _build_gateway(args)
        _, manifest = _execute_plan(store=store, run_dir=run_dir, specs=specs, gateway=gateway)
    else:
        manifest = store.load_manifest(run_dir)

    print(f"OncoClaw run created: {run_id}")
    print(f"SOP source: {sop_doc.source}")
    print(f"Run dir: {run_dir}")
    print(f"Execute mode: {args.execute}")
    print("Execution plan:")
    print(json.dumps(manifest["execution_plan"], indent=2, ensure_ascii=False))
    return 0


def cmd_continue(args: argparse.Namespace) -> int:
    run_dir = _resolve_run_dir(args.output_root, args.run_id)
    if not run_dir.exists():
        raise FileNotFoundError(f"Run directory not found: {run_dir}")

    store = RunStateStore(args.output_root)
    state = store.load_state(run_dir)
    sop_doc = load_sop(state["sop_source"])
    registry = compile_capabilities(sop_doc)
    specs = sorted(registry.list_all(), key=lambda x: x.step_no)

    gateway = _build_gateway(args)
    _, manifest = _execute_plan(
        store=store,
        run_dir=run_dir,
        specs=specs,
        gateway=gateway,
        from_capability=args.from_capability,
    )
    print(f"OncoClaw run continued: {args.run_id}")
    print(f"Run dir: {run_dir}")
    print("Execution plan:")
    print(json.dumps(manifest["execution_plan"], indent=2, ensure_ascii=False))
    return 0


def cmd_inspect(args: argparse.Namespace) -> int:
    run_dir = _resolve_run_dir(args.output_root, args.run_id)
    if not run_dir.exists():
        raise FileNotFoundError(f"Run directory not found: {run_dir}")
    store = RunStateStore(args.output_root)
    state = store.load_state(run_dir)
    manifest = store.load_manifest(run_dir)
    payload = {
        "run_id": state.get("run_id"),
        "created_at": state.get("created_at"),
        "sop_source": state.get("sop_source"),
        "step_status": state.get("step_status", {}),
        "evidence_count": len(manifest.get("evidence", [])),
        "artifact_count": len(manifest.get("artifacts", [])),
    }
    print(json.dumps(payload, indent=2, ensure_ascii=False))
    return 0


def cmd_report(args: argparse.Namespace) -> int:
    run_dir = _resolve_run_dir(args.output_root, args.run_id)
    if not run_dir.exists():
        raise FileNotFoundError(f"Run directory not found: {run_dir}")

    store = RunStateStore(args.output_root)
    state = store.load_state(run_dir)
    manifest = store.load_manifest(run_dir)
    engine = ReportEngine()
    model = engine.build_report_model(manifest=manifest, state=state)
    paths = engine.write_report_files(run_dir=run_dir, report_model=model)
    print(f"Report generated for run: {args.run_id}")
    print(f"Markdown: {paths['markdown']}")
    print(f"JSON: {paths['json']}")
    return 0


def _add_execution_backend_args(parser: argparse.ArgumentParser) -> None:
    parser.add_argument(
        "--execution-backend",
        default="mock",
        choices=["mock", "remote_http", "llm_http"],
        help="Execution backend for capability invocation",
    )
    parser.add_argument(
        "--remote-endpoint",
        default=None,
        help="Remote provider base endpoint, e.g. http://host:port/v1",
    )
    parser.add_argument(
        "--remote-api-key",
        default=None,
        help="Optional bearer token for remote provider",
    )
    parser.add_argument(
        "--remote-timeout-seconds",
        type=int,
        default=30,
        help="HTTP timeout in seconds for remote provider calls",
    )
    parser.add_argument(
        "--poll-interval-seconds",
        type=int,
        default=5,
        help="Polling interval for remote job status",
    )
    parser.add_argument(
        "--max-wait-seconds",
        type=int,
        default=1800,
        help="Maximum wait time for a remote job",
    )
    parser.add_argument(
        "--llm-config",
        default=str(Path("OncoClaw") / "config" / "llm_config.json"),
        help="Path to llm config json",
    )
    parser.add_argument(
        "--llm-endpoint",
        default=os.environ.get("ONCOCLAW_LLM_BASE_URL"),
        help="OpenAI-compatible base URL ending with /v1",
    )
    parser.add_argument(
        "--llm-api-key",
        default=os.environ.get("ONCOCLAW_LLM_API_KEY"),
        help="OpenAI-compatible API key",
    )
    parser.add_argument(
        "--llm-model",
        default=os.environ.get("ONCOCLAW_LLM_MODEL"),
        help="OpenAI-compatible model name",
    )
    parser.add_argument(
        "--llm-api-mode",
        default=os.environ.get("ONCOCLAW_LLM_API_MODE", "chat_completions"),
        choices=["chat_completions", "responses"],
        help="LLM API mode",
    )
    parser.add_argument(
        "--llm-timeout-seconds",
        type=int,
        default=90,
        help="HTTP timeout for LLM requests",
    )


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="oncoclaw")
    sub = parser.add_subparsers(dest="command", required=True)

    p_run = sub.add_parser("run", help="Create a run and optionally execute capability plan")
    p_run.add_argument(
        "--sop",
        default=str(Path("src/reference/sop_data_req.md")),
        help="Path to SOP markdown file",
    )
    p_run.add_argument(
        "--output-root",
        default=str(Path("OncoClaw") / "runs"),
        help="Root directory for run outputs",
    )
    p_run.add_argument("--run-id", default=None, help="Optional explicit run id")
    p_run.add_argument(
        "--execute",
        action="store_true",
        help="Execute plan and write evidence",
    )
    _add_execution_backend_args(p_run)
    p_run.set_defaults(func=cmd_run)

    p_continue = sub.add_parser("continue", help="Continue an existing run")
    p_continue.add_argument("--run-id", required=True, help="Existing run id")
    p_continue.add_argument(
        "--output-root",
        default=str(Path("OncoClaw") / "runs"),
        help="Root directory for run outputs",
    )
    p_continue.add_argument(
        "--from-capability",
        default=None,
        help="Optional capability_id to resume from",
    )
    _add_execution_backend_args(p_continue)
    p_continue.set_defaults(func=cmd_continue)

    p_inspect = sub.add_parser("inspect", help="Inspect run state summary")
    p_inspect.add_argument("--run-id", required=True, help="Existing run id")
    p_inspect.add_argument(
        "--output-root",
        default=str(Path("OncoClaw") / "runs"),
        help="Root directory for run outputs",
    )
    p_inspect.set_defaults(func=cmd_inspect)

    p_report = sub.add_parser("report", help="Generate final report from run artifacts")
    p_report.add_argument("--run-id", required=True, help="Existing run id")
    p_report.add_argument(
        "--output-root",
        default=str(Path("OncoClaw") / "runs"),
        help="Root directory for run outputs",
    )
    p_report.set_defaults(func=cmd_report)
    return parser


def main() -> int:
    parser = build_parser()
    args = parser.parse_args()
    return args.func(args)


if __name__ == "__main__":
    raise SystemExit(main())
