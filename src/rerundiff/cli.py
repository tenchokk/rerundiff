from __future__ import annotations

import argparse
import sys
import tempfile
from pathlib import Path

from . import __version__
from .compare import DIFFERENT, IDENTICAL, WITHIN_TOLERANCE, compare_paths
from .runner import RunFailed, run_once

LABELS = {IDENTICAL: "SAME", WITHIN_TOLERANCE: "NEAR", DIFFERENT: "DIFF"}


def report(results, title: str) -> bool:
    print(title)
    for r in results:
        line = f"  [{LABELS[r.status]}] {r.name}"
        if r.summary:
            line += f": {r.summary}"
        print(line)
        for example in r.examples:
            print(f"         {example}")
    return all(r.status != DIFFERENT for r in results)


def cmd_compare(args) -> int:
    a, b = Path(args.a), Path(args.b)
    for p in (a, b):
        if not p.exists():
            print(f"rerundiff: {p} does not exist", file=sys.stderr)
            return 2
    ok = report(compare_paths(a, b, args.tol), f"{a} vs {b}")
    print("\nresult: " + ("outputs match" if ok else "outputs differ"))
    return 0 if ok else 1


def cmd_run(args) -> int:
    command = args.command[1:] if args.command[:1] == ["--"] else args.command
    if not command:
        print("rerundiff: give the command after '--'", file=sys.stderr)
        return 2
    if args.runs < 2:
        print("rerundiff: --runs must be at least 2", file=sys.stderr)
        return 2
    outputs = [Path(o) for o in args.output]
    keep = Path(args.keep) if args.keep else None
    if keep and keep.exists() and any(keep.iterdir()):
        print(f"rerundiff: --keep directory {keep} is not empty", file=sys.stderr)
        return 2

    with tempfile.TemporaryDirectory(prefix="rerundiff_") as tmp:
        root = keep or Path(tmp)
        runs = []
        try:
            for i in range(1, args.runs + 1):
                print(f"run {i}/{args.runs}: {' '.join(command)}", flush=True)
                run = run_once(command, outputs, root / f"run{i}", i, args.quiet)
                print(f"  finished in {run.seconds:.1f}s", flush=True)
                for path in run.stale:
                    print(f"  warning: {path} was not rewritten by this run")
                runs.append(run)
        except RunFailed as e:
            print(f"rerundiff: {e}", file=sys.stderr)
            return 2

        print()
        ok = True
        for run in runs[1:]:
            results = []
            for i, out in enumerate(outputs):
                name = f"{i}_{out.name}"
                for r in compare_paths(runs[0].snapshot / name, run.snapshot / name, args.tol):
                    r.name = str(out) if out.is_file() else f"{out}/{r.name}"
                    results.append(r)
            ok &= report(results, f"run 1 vs run {run.index}")
        print("\nresult: " + ("deterministic" if ok else "NOT deterministic"))
        if keep:
            print(f"snapshots kept in {keep}")
        return 0 if ok else 1


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(
        prog="rerundiff",
        description="Run a command more than once and report exactly where its outputs differ.",
    )
    p.add_argument("--version", action="version", version=f"rerundiff {__version__}")
    sub = p.add_subparsers(dest="mode", required=True)

    run = sub.add_parser("run", help="run a command several times and compare its outputs")
    run.add_argument("-o", "--output", action="append", required=True, metavar="PATH",
                     help="file or directory the command writes; repeatable")
    run.add_argument("-n", "--runs", type=int, default=2, help="number of runs (default 2)")
    run.add_argument("--tol", type=float, default=0.0, help="absolute tolerance for numeric cells in csv/tsv")
    run.add_argument("--keep", metavar="DIR", help="keep a copy of every run's outputs here")
    run.add_argument("--quiet", action="store_true", help="hide the command's own output")
    run.add_argument("command", nargs=argparse.REMAINDER, help="the command, after '--'")
    run.set_defaults(func=cmd_run)

    compare = sub.add_parser("compare", help="compare two existing files or directories")
    compare.add_argument("a")
    compare.add_argument("b")
    compare.add_argument("--tol", type=float, default=0.0, help="absolute tolerance for numeric cells in csv/tsv")
    compare.set_defaults(func=cmd_compare)
    return p


def main(argv=None) -> int:
    args = build_parser().parse_args(argv)
    return args.func(args)


if __name__ == "__main__":
    sys.exit(main())
