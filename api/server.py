from __future__ import annotations

from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path
from urllib.parse import urlparse
import argparse
import json

from OncoClaw.capabilities.registry import compile_capabilities
from OncoClaw.reports.report_engine import ReportEngine
from OncoClaw.runtime.state import RunStateStore
from OncoClaw.sop.sop_loader import load_sop


def _json_response(handler: BaseHTTPRequestHandler, code: int, payload: dict) -> None:
    body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
    handler.send_response(code)
    handler.send_header("Content-Type", "application/json; charset=utf-8")
    handler.send_header("Content-Length", str(len(body)))
    handler.end_headers()
    handler.wfile.write(body)


def _read_json(handler: BaseHTTPRequestHandler) -> dict:
    length = int(handler.headers.get("Content-Length", "0"))
    if length == 0:
        return {}
    body = handler.rfile.read(length).decode("utf-8")
    return json.loads(body) if body else {}


class OncoClawAPIHandler(BaseHTTPRequestHandler):
    output_root = str(Path("OncoClaw") / "runs")
    default_sop = str(Path("src/reference/sop_data_req.md"))

    def do_POST(self) -> None:
        parsed = urlparse(self.path)
        if parsed.path == "/v1/runs":
            self._post_runs()
            return
        if parsed.path == "/v1/chat/completions":
            self._post_chat_completions()
            return
        if parsed.path == "/v1/responses":
            self._post_responses()
            return
        _json_response(self, 404, {"error": "not_found"})

    def do_GET(self) -> None:
        parsed = urlparse(self.path)
        parts = [p for p in parsed.path.split("/") if p]
        # /v1/runs/{run_id}
        if len(parts) == 3 and parts[0] == "v1" and parts[1] == "runs":
            self._get_run(parts[2])
            return
        # /v1/runs/{run_id}/report
        if len(parts) == 4 and parts[0] == "v1" and parts[1] == "runs" and parts[3] == "report":
            self._get_report(parts[2])
            return
        _json_response(self, 404, {"error": "not_found"})

    def _post_runs(self) -> None:
        req = _read_json(self)
        sop_path = req.get("sop", self.default_sop)
        run_id = req.get("run_id")
        if not run_id:
            _json_response(self, 400, {"error": "run_id is required"})
            return

        sop_doc = load_sop(sop_path)
        registry = compile_capabilities(sop_doc)
        specs = sorted(registry.list_all(), key=lambda x: x.step_no)

        store = RunStateStore(self.output_root)
        run_dir = store.create_run(run_id=run_id, sop_source=sop_doc.source, specs=specs)
        manifest = {
            "run_id": run_id,
            "sop_source": sop_doc.source,
            "created_at": req.get("created_at"),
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
        _json_response(
            self,
            200,
            {
                "run_id": run_id,
                "run_dir": str(run_dir),
                "status": "planned",
                "capabilities": [s.capability_id for s in specs],
            },
        )

    def _get_run(self, run_id: str) -> None:
        run_dir = Path(self.output_root) / run_id
        if not run_dir.exists():
            _json_response(self, 404, {"error": "run_not_found", "run_id": run_id})
            return
        store = RunStateStore(self.output_root)
        state = store.load_state(run_dir)
        manifest = store.load_manifest(run_dir)
        _json_response(
            self,
            200,
            {
                "run_id": run_id,
                "state": state,
                "execution_plan": manifest.get("execution_plan", []),
                "artifact_count": len(manifest.get("artifacts", [])),
                "evidence_count": len(manifest.get("evidence", [])),
            },
        )

    def _get_report(self, run_id: str) -> None:
        run_dir = Path(self.output_root) / run_id
        if not run_dir.exists():
            _json_response(self, 404, {"error": "run_not_found", "run_id": run_id})
            return
        store = RunStateStore(self.output_root)
        state = store.load_state(run_dir)
        manifest = store.load_manifest(run_dir)
        engine = ReportEngine()
        model = engine.build_report_model(manifest=manifest, state=state)
        _json_response(self, 200, {"run_id": run_id, "report": model})

    def _post_chat_completions(self) -> None:
        req = _read_json(self)
        user_text = ""
        messages = req.get("messages", [])
        if messages:
            user_text = messages[-1].get("content", "")
        _json_response(
            self,
            200,
            {
                "id": "chatcmpl-oncoclaw",
                "object": "chat.completion",
                "choices": [
                    {
                        "index": 0,
                        "message": {
                            "role": "assistant",
                            "content": (
                                "OncoClaw API online. Use POST /v1/runs to create SOP runs. "
                                f"Last user message: {user_text}"
                            ),
                        },
                        "finish_reason": "stop",
                    }
                ],
            },
        )

    def _post_responses(self) -> None:
        req = _read_json(self)
        input_text = req.get("input", "")
        _json_response(
            self,
            200,
            {
                "id": "resp-oncoclaw",
                "object": "response",
                "output": [
                    {
                        "type": "message",
                        "role": "assistant",
                        "content": [
                            {
                                "type": "output_text",
                                "text": (
                                    "OncoClaw API online. Use POST /v1/runs for run creation. "
                                    f"Input preview: {str(input_text)[:120]}"
                                ),
                            }
                        ],
                    }
                ],
            },
        )

    def log_message(self, fmt: str, *args) -> None:
        # Keep stdout clean for CLI-driven usage.
        return


def main() -> int:
    parser = argparse.ArgumentParser(prog="oncoclaw-api")
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", type=int, default=8787)
    parser.add_argument("--output-root", default=str(Path("OncoClaw") / "runs"))
    parser.add_argument("--default-sop", default=str(Path("src/reference/sop_data_req.md")))
    args = parser.parse_args()

    OncoClawAPIHandler.output_root = args.output_root
    OncoClawAPIHandler.default_sop = args.default_sop
    server = HTTPServer((args.host, args.port), OncoClawAPIHandler)
    print(f"OncoClaw API listening on http://{args.host}:{args.port}")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

