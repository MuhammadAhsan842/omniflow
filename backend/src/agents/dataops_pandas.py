"""Subprocess pandas sandbox: AST-hardened `transform(df)` only."""

from __future__ import annotations

import ast
import asyncio
import json
import logging
import sys
import tempfile
from pathlib import Path
from typing import Any, Dict, List, Set, Tuple

logger = logging.getLogger(__name__)

_FORBIDDEN_NAMES: Set[str] = {
    "open",
    "exec",
    "eval",
    "compile",
    "__import__",
    "input",
    "breakpoint",
    "globals",
    "locals",
    "vars",
    "getattr",
    "setattr",
    "delattr",
    "subprocess",
    "os",
    "sys",
    "socket",
    "shutil",
    "pathlib",
    "requests",
    "httpx",
    "pickle",
    "marshal",
}

_ALLOWED_IMPORT_MODULES = frozenset({"pandas", "numpy", "math", "json"})


def _validate_transform_source(src: str) -> None:
    s = src.strip()
    if not s.startswith("def transform"):
        raise ValueError("Source must start with def transform(df): ...")
    if len(s) > 24_000:
        raise ValueError("Source too long")
    tree = ast.parse(s)
    has_transform = any(
        isinstance(n, ast.FunctionDef) and n.name == "transform" for n in tree.body
    )
    if not has_transform:
        raise ValueError("Source must define transform(df)")
    for node in ast.walk(tree):
        if isinstance(node, ast.Import) or isinstance(node, ast.ImportFrom):
            mods = []
            if isinstance(node, ast.Import):
                mods = [a.name.split(".")[0] for a in node.names]
            else:
                if node.module:
                    mods = [node.module.split(".")[0]]
            for m in mods:
                if m not in _ALLOWED_IMPORT_MODULES:
                    raise ValueError(f"Disallowed import: {m}")
        if isinstance(node, ast.Name) and node.id in _FORBIDDEN_NAMES:
            raise ValueError(f"Disallowed identifier: {node.id}")
        if isinstance(node, ast.Attribute):
            if node.attr.startswith("_"):
                raise ValueError("No dunder/private attribute access")


_RUNNER_TEMPLATE = """
import json, sys
import pandas as pd
import numpy as np
import math

USER_TRANSFORM_PLACEHOLDER

def main():
    rows = json.load(sys.stdin)
    df = pd.DataFrame(rows)
    out = transform(df)
    if isinstance(out, pd.DataFrame):
        rec = out.where(pd.notnull(out), None).to_dict(orient="records")
        print(json.dumps({"ok": True, "kind": "dataframe", "rows": rec[:500], "shape": list(out.shape)}))
    elif isinstance(out, pd.Series):
        vals = out.where(pd.notnull(out), None).tolist()[:500]
        print(json.dumps({"ok": True, "kind": "series", "values": vals}))
    else:
        print(json.dumps({"ok": True, "kind": "scalar", "value": str(out)}))

if __name__ == "__main__":
    main()
"""


def _build_runner_script(user_src: str) -> str:
    return _RUNNER_TEMPLATE.replace("USER_TRANSFORM_PLACEHOLDER", user_src)


async def run_pandas_sandbox(
    *,
    transform_source: str,
    rows: List[Dict[str, Any]],
    timeout_sec: float = 12.0,
) -> Dict[str, Any]:
    try:
        _validate_transform_source(transform_source)
    except Exception as e:
        return {"ok": False, "phase": "validate", "error": str(e)}
    script = _build_runner_script(transform_source)
    payload = json.dumps(rows, default=str).encode("utf-8")
    with tempfile.NamedTemporaryFile(mode="w", suffix=".py", delete=False, encoding="utf-8") as f:
        f.write(script)
        path = f.name
    try:
        proc = await asyncio.create_subprocess_exec(
            sys.executable,
            "-u",
            path,
            stdin=asyncio.subprocess.PIPE,
            stdout=asyncio.subprocess.PIPE,
            stderr=asyncio.subprocess.PIPE,
        )
        out_b, err_b = await asyncio.wait_for(proc.communicate(payload), timeout=timeout_sec)
        if proc.returncode != 0:
            return {
                "ok": False,
                "error": (err_b or b"").decode("utf-8", errors="replace")[:4000],
                "returncode": proc.returncode,
            }
        line = (out_b or b"").decode("utf-8", errors="replace").strip().splitlines()
        raw = line[-1] if line else "{}"
        return json.loads(raw)
    except asyncio.TimeoutError:
        return {"ok": False, "error": f"subprocess timeout ({timeout_sec}s)"}
    except Exception as e:
        return {"ok": False, "error": str(e)}
    finally:
        try:
            Path(path).unlink(missing_ok=True)
        except Exception:
            pass
