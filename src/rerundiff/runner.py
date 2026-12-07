from __future__ import annotations

import shutil
import subprocess
import time
from dataclasses import dataclass
from pathlib import Path


@dataclass
class Run:
    index: int
    seconds: float
    snapshot: Path
    stale: list


class RunFailed(Exception):
    pass


def _mtimes(outputs):
    stamps = {}
    for out in outputs:
        paths = [out] if out.is_file() else [p for p in out.rglob("*") if p.is_file()] if out.is_dir() else []
        stamps.update({p: p.stat().st_mtime_ns for p in paths})
    return stamps


def _snapshot(outputs, target: Path):
    target.mkdir(parents=True)
    for i, out in enumerate(outputs):
        dest = target / f"{i}_{out.name}"
        if out.is_dir():
            shutil.copytree(out, dest)
        else:
            shutil.copy2(out, dest)


def run_once(command, outputs, snapshot: Path, index: int, quiet: bool = False) -> Run:
    before = _mtimes(outputs)
    start = time.perf_counter()
    try:
        completed = subprocess.run(
            command,
            stdout=subprocess.DEVNULL if quiet else None,
            stderr=subprocess.DEVNULL if quiet else None,
        )
    except FileNotFoundError as e:
        raise RunFailed(f"cannot start the command: {e}") from e
    seconds = time.perf_counter() - start
    if completed.returncode != 0:
        raise RunFailed(f"run {index} exited with code {completed.returncode}")
    missing = [str(o) for o in outputs if not o.exists()]
    if missing:
        raise RunFailed(f"run {index} did not produce: {', '.join(missing)}")
    after = _mtimes(outputs)
    stale = [str(p) for p, stamp in after.items() if before.get(p) == stamp]
    _snapshot(outputs, snapshot)
    return Run(index, seconds, snapshot, stale)
