"""Deterministic, process-isolated execution of participant submissions."""

from __future__ import annotations

import json
import os
import subprocess
import sys
import tempfile
from typing import Any


DEFAULT_TIMEOUT_SECONDS = 3.0
MAX_OUTPUT_BYTES = 1_000_000


_HARNESS = r'''
import ast
import contextlib
import io
import json
import random
import re
import sys

ALLOWED_IMPORTS = {
    "bisect", "collections", "functools", "heapq", "itertools", "math",
    "re", "string", "typing",
}

payload = json.loads(sys.stdin.read())
code = payload["code"]
problem = payload["problem"]
random.seed(0)

def safe_import(name, globals=None, locals=None, fromlist=(), level=0):
    root = name.split(".", 1)[0]
    if level or root not in ALLOWED_IMPORTS:
        raise ImportError(f"Import of {name!r} is not allowed in study submissions")
    return __import__(name, globals, locals, fromlist, level)

safe_builtins = {
    "True": True, "False": False, "None": None,
    "len": len, "range": range, "str": str, "int": int, "float": float,
    "bool": bool, "list": list, "dict": dict, "set": set, "tuple": tuple,
    "enumerate": enumerate, "reversed": reversed, "sum": sum, "min": min,
    "max": max, "abs": abs, "all": all, "any": any, "sorted": sorted,
    "ord": ord, "chr": chr, "zip": zip, "map": map, "filter": filter,
    "isinstance": isinstance, "Exception": Exception, "ValueError": ValueError,
    "TypeError": TypeError, "IndexError": IndexError, "KeyError": KeyError,
    "__import__": safe_import,
}

def emit(value):
    print(json.dumps(value, ensure_ascii=False, default=repr))

try:
    tree = ast.parse(code, mode="exec")
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            names = [alias.name for alias in node.names]
        elif isinstance(node, ast.ImportFrom):
            names = [node.module or ""]
        else:
            continue
        for name in names:
            if name.split(".", 1)[0] not in ALLOWED_IMPORTS:
                raise ImportError(f"Import of {name!r} is not allowed in study submissions")

    namespace = {"re": re}
    captured = io.StringIO()
    with contextlib.redirect_stdout(captured), contextlib.redirect_stderr(captured):
        exec(compile(tree, "<participant_submission>", "exec"),
             {"__builtins__": safe_builtins, "re": re}, namespace)
except BaseException as exc:
    emit({"passed": False, "error": f"Code execution error: {exc}", "results": []})
    raise SystemExit(0)

function_name = problem["function_name"]
if function_name not in namespace or not callable(namespace[function_name]):
    emit({"passed": False, "error": f"Function {function_name} was not defined.", "results": []})
    raise SystemExit(0)

fn = namespace[function_name]
results = []
for test in problem["tests"]:
    args = test.get("args", [])
    kwargs = test.get("kwargs", {})
    expected = test["expected"]
    try:
        captured = io.StringIO()
        with contextlib.redirect_stdout(captured), contextlib.redirect_stderr(captured):
            actual = fn(*args, **kwargs)
        passed = actual == expected
        shown_actual = actual
    except BaseException as exc:
        shown_actual = f"Error: {exc}"
        passed = False
    results.append({
        "args": args, "kwargs": kwargs, "expected": expected,
        "actual": shown_actual, "passed": passed,
    })

emit({"passed": all(item["passed"] for item in results), "error": None, "results": results})
'''


def _limit_child_resources() -> None:
    """Apply conservative POSIX limits before participant code starts."""
    try:
        import resource

        resource.setrlimit(resource.RLIMIT_CPU, (2, 2))
        resource.setrlimit(resource.RLIMIT_FSIZE, (MAX_OUTPUT_BYTES, MAX_OUTPUT_BYTES))
        resource.setrlimit(resource.RLIMIT_NOFILE, (32, 32))
    except (ImportError, OSError, ValueError):
        # The wall-clock timeout and isolated temporary directory still apply.
        pass


def run_function_tests(
    code: str,
    problem: dict[str, Any],
    timeout_seconds: float = DEFAULT_TIMEOUT_SECONDS,
) -> dict[str, Any]:
    """Run one submission in a fresh isolated interpreter with fixed settings."""
    payload = json.dumps({"code": code, "problem": problem}, ensure_ascii=False)
    environment = {
        "PATH": os.environ.get("PATH", ""),
        "LANG": "C.UTF-8",
        "LC_ALL": "C.UTF-8",
        "TZ": "UTC",
    }

    try:
        with tempfile.TemporaryDirectory(prefix="empowered-study-test-") as workdir:
            completed = subprocess.run(
                [sys.executable, "-I", "-S", "-c", _HARNESS],
                input=payload,
                text=True,
                capture_output=True,
                cwd=workdir,
                env=environment,
                timeout=timeout_seconds,
                check=False,
                preexec_fn=_limit_child_resources if os.name == "posix" else None,
            )
    except subprocess.TimeoutExpired:
        return {
            "passed": False,
            "error": f"Execution timed out after {timeout_seconds:g} seconds.",
            "results": [],
        }

    if len(completed.stdout.encode("utf-8")) > MAX_OUTPUT_BYTES:
        return {"passed": False, "error": "Execution output limit exceeded.", "results": []}

    try:
        result = json.loads(completed.stdout)
    except json.JSONDecodeError:
        detail = completed.stderr.strip() or f"child exit code {completed.returncode}"
        return {"passed": False, "error": f"Isolated execution failed: {detail}", "results": []}

    if not isinstance(result, dict):
        return {"passed": False, "error": "Isolated execution returned invalid data.", "results": []}
    return result
