from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import List


@dataclass(frozen=True)
class SopRow:
    index: int
    step_text: str
    platform: str
    required_data: str
    expected_result: str
    result_location: str


@dataclass(frozen=True)
class SopDocument:
    source: str
    rows: List[SopRow]


def _extract_table_rows(raw: str) -> List[SopRow]:
    rows: List[SopRow] = []
    for line in raw.splitlines():
        line = line.strip()
        if not line.startswith("|"):
            continue
        if set(line.replace("|", "").replace("-", "").replace(" ", "")) == set():
            continue
        cells = [c.strip() for c in line.strip("|").split("|")]
        if len(cells) < 5:
            continue
        # Skip header row heuristically.
        if "step" in cells[0].lower() or "步骤" in cells[0]:
            continue
        # Normalize to 5 columns.
        while len(cells) < 5:
            cells.append("")
        rows.append(
            SopRow(
                index=len(rows) + 1,
                step_text=cells[0],
                platform=cells[1],
                required_data=cells[2],
                expected_result=cells[3],
                result_location=cells[4],
            )
        )
    return rows


def load_sop(path: str) -> SopDocument:
    p = Path(path)
    if not p.exists():
        raise FileNotFoundError(f"SOP file not found: {p}")

    # Try common encodings; keep best effort for current dataset exports.
    encodings = ["utf-8", "utf-8-sig", "gb18030", "gbk", "cp936"]
    raw = None
    for enc in encodings:
        try:
            raw = p.read_text(encoding=enc)
            break
        except UnicodeDecodeError:
            continue
    if raw is None:
        raw = p.read_text(encoding="utf-8", errors="replace")

    rows = _extract_table_rows(raw)
    if not rows:
        raise ValueError(f"Could not parse SOP table rows from {p}")
    return SopDocument(source=str(p.resolve()), rows=rows)

