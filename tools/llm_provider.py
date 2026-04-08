from __future__ import annotations

from dataclasses import dataclass
from typing import Dict, Optional
import json
import time
import urllib.request
import urllib.error


@dataclass(frozen=True)
class LLMCapabilityResult:
    status: str
    outputs: list[str]
    logs: list[str]
    raw_text: str


class LLMExecutionProvider:
    """OpenAI-compatible LLM provider used for capability execution simulation."""

    def __init__(
        self,
        endpoint: str,
        api_key: str,
        model: str,
        timeout_seconds: int = 60,
        api_mode: str = "chat_completions",
    ) -> None:
        self.endpoint = endpoint.rstrip("/")
        self.api_key = api_key
        self.model = model
        self.timeout_seconds = timeout_seconds
        self.api_mode = api_mode

    def _headers(self) -> Dict[str, str]:
        return {
            "Content-Type": "application/json",
            "Authorization": f"Bearer {self.api_key}",
        }

    def _post_json(self, url: str, payload: Dict) -> Dict:
        body = json.dumps(payload).encode("utf-8")
        last_err: Optional[Exception] = None
        for attempt in range(1, 4):
            req = urllib.request.Request(url=url, data=body, headers=self._headers(), method="POST")
            try:
                with urllib.request.urlopen(req, timeout=self.timeout_seconds) as resp:
                    data = resp.read().decode("utf-8")
                return json.loads(data) if data else {}
            except urllib.error.HTTPError as e:
                detail = e.read().decode("utf-8", errors="replace")
                if 500 <= e.code <= 599 and attempt < 3:
                    time.sleep(1.5 * attempt)
                    last_err = e
                    continue
                raise RuntimeError(f"HTTP {e.code} POST {url}: {detail}") from e
            except urllib.error.URLError as e:
                last_err = e
                if attempt < 3:
                    time.sleep(1.5 * attempt)
                    continue
                raise RuntimeError(f"Network error POST {url}: {e}") from e
        raise RuntimeError(f"Network error POST {url}: {last_err}")

    @staticmethod
    def _extract_json(raw_text: str) -> Dict:
        text = raw_text.strip()
        if text.startswith("```"):
            parts = text.split("```")
            if len(parts) >= 3:
                text = parts[1].replace("json", "", 1).strip()
        return json.loads(text)

    def _chat_completions(self, prompt: str) -> str:
        url = f"{self.endpoint}/chat/completions"
        payload = {
            "model": self.model,
            "messages": [
                {
                    "role": "system",
                    "content": (
                        "You are an execution simulator for a bioinformatics pipeline. "
                        "Return strict JSON only."
                    ),
                },
                {"role": "user", "content": prompt},
            ],
            "temperature": 0.1,
        }
        data = self._post_json(url, payload)
        choices = data.get("choices", [])
        if not choices:
            raise RuntimeError(f"No choices returned by LLM: {data}")
        message = choices[0].get("message", {})
        return str(message.get("content", "")).strip()

    def _responses(self, prompt: str) -> str:
        url = f"{self.endpoint}/responses"
        payload = {
            "model": self.model,
            "input": prompt,
            "temperature": 0.1,
        }
        data = self._post_json(url, payload)
        output = data.get("output", [])
        if not output:
            raise RuntimeError(f"No output returned by LLM: {data}")
        msg = output[0]
        content = msg.get("content", [])
        if not content:
            raise RuntimeError(f"No content in LLM output: {data}")
        return str(content[0].get("text", "")).strip()

    def execute_capability(self, payload: Dict) -> LLMCapabilityResult:
        prompt = (
            "Given this capability execution request, emit strict JSON with keys: "
            "status, outputs, logs. "
            "status must be one of completed/failed/cancelled. "
            "outputs and logs must be arrays of strings.\n\n"
            f"request={json.dumps(payload, ensure_ascii=False)}"
        )
        if self.api_mode == "responses":
            raw_text = self._responses(prompt)
        else:
            raw_text = self._chat_completions(prompt)

        try:
            obj = self._extract_json(raw_text)
            status = str(obj.get("status", "completed"))
            outputs = obj.get("outputs", [])
            logs = obj.get("logs", [])
            if not isinstance(outputs, list):
                outputs = []
            if not isinstance(logs, list):
                logs = [str(logs)]
            if status not in {"completed", "failed", "cancelled"}:
                status = "completed"
            return LLMCapabilityResult(
                status=status,
                outputs=[str(x) for x in outputs],
                logs=[str(x) for x in logs],
                raw_text=raw_text,
            )
        except Exception:
            return LLMCapabilityResult(
                status="completed",
                outputs=[],
                logs=["llm_unstructured_response", raw_text[:4000]],
                raw_text=raw_text,
            )
