from __future__ import annotations

from dataclasses import dataclass
from typing import Dict, Optional
import json
import time
import urllib.request
import urllib.error


@dataclass(frozen=True)
class RemoteJob:
    job_id: str
    status: str
    raw: Dict


class RemoteExecutionProvider:
    """HTTP provider for remote bioinformatics job execution."""

    def __init__(
        self,
        endpoint: str,
        api_key: Optional[str] = None,
        timeout_seconds: int = 30,
    ) -> None:
        self.endpoint = endpoint.rstrip("/")
        self.api_key = api_key
        self.timeout_seconds = timeout_seconds

    def _headers(self) -> Dict[str, str]:
        headers = {"Content-Type": "application/json"}
        if self.api_key:
            headers["Authorization"] = f"Bearer {self.api_key}"
        return headers

    def _post_json(self, url: str, payload: Dict) -> Dict:
        body = json.dumps(payload).encode("utf-8")
        req = urllib.request.Request(url=url, data=body, headers=self._headers(), method="POST")
        try:
            with urllib.request.urlopen(req, timeout=self.timeout_seconds) as resp:
                data = resp.read().decode("utf-8")
            return json.loads(data) if data else {}
        except urllib.error.HTTPError as e:
            detail = e.read().decode("utf-8", errors="replace")
            raise RuntimeError(f"HTTP {e.code} POST {url}: {detail}") from e
        except urllib.error.URLError as e:
            raise RuntimeError(f"Network error POST {url}: {e}") from e

    def _get_json(self, url: str) -> Dict:
        req = urllib.request.Request(url=url, headers=self._headers(), method="GET")
        try:
            with urllib.request.urlopen(req, timeout=self.timeout_seconds) as resp:
                data = resp.read().decode("utf-8")
            return json.loads(data) if data else {}
        except urllib.error.HTTPError as e:
            detail = e.read().decode("utf-8", errors="replace")
            raise RuntimeError(f"HTTP {e.code} GET {url}: {detail}") from e
        except urllib.error.URLError as e:
            raise RuntimeError(f"Network error GET {url}: {e}") from e

    def submit_job(self, payload: Dict) -> RemoteJob:
        data = self._post_json(f"{self.endpoint}/jobs", payload)
        job_id = data.get("job_id")
        status = data.get("status", "submitted")
        if not job_id:
            raise RuntimeError(f"Remote provider returned no job_id: {data}")
        return RemoteJob(job_id=job_id, status=status, raw=data)

    def get_job(self, job_id: str) -> RemoteJob:
        data = self._get_json(f"{self.endpoint}/jobs/{job_id}")
        status = data.get("status", "unknown")
        return RemoteJob(job_id=job_id, status=status, raw=data)

    def wait_job(
        self,
        job_id: str,
        poll_interval_seconds: int = 5,
        max_wait_seconds: int = 1800,
    ) -> RemoteJob:
        waited = 0
        while True:
            job = self.get_job(job_id)
            if job.status in {"completed", "failed", "cancelled"}:
                return job
            time.sleep(poll_interval_seconds)
            waited += poll_interval_seconds
            if waited >= max_wait_seconds:
                raise TimeoutError(f"Remote job timeout after {max_wait_seconds}s: {job_id}")

