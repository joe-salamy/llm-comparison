"""LLM fallback for OpenCode Go -> Artificial Analysis model-name matching.

Deterministic matching in ``update_opencode_go`` handles routine spelling
drift (effort suffixes, date stamps, vendor prefixes, plan labels). Names it
cannot pair are sent in one batch to an ``omp`` print-mode session. Answers
are accepted only when they name a real AA row and keep every version number
of the Go name; accepted pairs persist in ``data/model_matches.json`` so each
decision is made once and reviewed in git.
"""

from __future__ import annotations

import json
import re
import shutil
import subprocess
from collections.abc import Mapping, Sequence
from pathlib import Path

DEFAULT_COMMAND = "omp"
TIMEOUT_SECONDS = 600
VERSION_PATTERN = re.compile(r"\d+(?:\.\d+)*")

PROMPT = """\
Match each OpenCode Go model name to the Artificial Analysis (AA) model name
for the same model. Ignore differences in punctuation, reasoning-effort
suffixes (Max, Xhigh, High, (low), Non-reasoning), date stamps (0813, 1017),
vendor prefixes (Tencent, Alibaba), and plan labels (Contributor, Free,
Preview, Exp, Peak, Off-Peak). The version number and size tier (Pro, Flash,
Plus, Max, Mini, Lite) must be the same model. When several AA effort
variants fit, choose the highest effort. Use null when AA has no row for the
same model; never pick a different version or family.

Reply with only a JSON object mapping every OpenCode Go name to an exact AA
name copied from the list, or null.

OpenCode Go names:
{go_names}

AA names:
{aa_names}
"""


def load_matches(path: Path) -> dict[str, str]:
    if not path.exists():
        return {}
    data = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(data, dict) or not all(
        isinstance(key, str) and isinstance(value, str) for key, value in data.items()
    ):
        raise ValueError(f"{path} must map OpenCode Go names to AA names")
    return data


def save_matches(matches: Mapping[str, str], path: Path) -> None:
    path.write_text(
        json.dumps(dict(sorted(matches.items())), indent=2, ensure_ascii=False) + "\n",
        encoding="utf-8",
    )


def versions(name: str) -> set[str]:
    return set(VERSION_PATTERN.findall(name))


def parse_reply(text: str) -> dict[str, object]:
    start, end = text.find("{"), text.rfind("}")
    if start == -1 or end < start:
        raise ValueError("reply contains no JSON object")
    data = json.loads(text[start : end + 1])
    if not isinstance(data, dict):
        raise ValueError("reply is not a JSON object")
    return data


def validate_proposals(
    proposals: Mapping[str, object],
    go_names: Sequence[str],
    aa_names: Sequence[str],
) -> tuple[dict[str, str], list[str]]:
    """Keep proposals naming a real AA row that preserves the Go versions."""
    known = set(aa_names)
    accepted: dict[str, str] = {}
    rejected: list[str] = []
    for go_name in go_names:
        aa_name = proposals.get(go_name)
        if aa_name is None:
            continue
        if not isinstance(aa_name, str) or aa_name not in known:
            rejected.append(f"{go_name} -> {aa_name!r} (not an AA model)")
        elif not versions(go_name) <= versions(aa_name):
            rejected.append(f"{go_name} -> {aa_name} (version mismatch)")
        else:
            accepted[go_name] = aa_name
    return accepted, rejected


def propose_matches(
    go_names: Sequence[str], aa_names: Sequence[str], *, command: str
) -> dict[str, object]:
    executable = shutil.which(command)
    if executable is None:
        raise RuntimeError(f"{command!r} not found on PATH")
    prompt = PROMPT.format(
        go_names="\n".join(go_names), aa_names="\n".join(dict.fromkeys(aa_names))
    )
    try:
        result = subprocess.run(
            [
                executable,
                "-p",
                "--no-session",
                "--no-tools",
                "--no-lsp",
                "--no-extensions",
                prompt,
            ],
            capture_output=True,
            encoding="utf-8",
            timeout=TIMEOUT_SECONDS,
            check=False,
        )
    except subprocess.TimeoutExpired as error:
        raise RuntimeError(f"{command} timed out after {TIMEOUT_SECONDS}s") from error
    if result.returncode != 0:
        detail = (result.stderr or result.stdout).strip().splitlines()[-1:]
        raise RuntimeError(f"{command} exited {result.returncode}: {' '.join(detail)}")
    return parse_reply(result.stdout)
