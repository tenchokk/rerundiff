from __future__ import annotations

import csv
import hashlib
import math
from dataclasses import dataclass, field
from pathlib import Path

IDENTICAL = "identical"
WITHIN_TOLERANCE = "within_tolerance"
DIFFERENT = "different"

TABLE_SUFFIXES = {".csv": ",", ".tsv": "\t", ".tab": "\t"}
MAX_EXAMPLES = 5


@dataclass
class FileResult:
    name: str
    status: str
    summary: str = ""
    examples: list = field(default_factory=list)


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _as_float(text: str):
    try:
        return float(text)
    except ValueError:
        return None


def _read_table(path: Path, delimiter: str):
    with open(path, newline="", encoding="utf-8-sig") as f:
        return list(csv.reader(f, delimiter=delimiter))


def compare_tables(a: Path, b: Path, delimiter: str, tolerance: float) -> FileResult:
    rows_a, rows_b = _read_table(a, delimiter), _read_table(b, delimiter)
    if len(rows_a) != len(rows_b):
        return FileResult(a.name, DIFFERENT, f"row count differs: {len(rows_a)} vs {len(rows_b)}")
    header = rows_a[0] if rows_a else []
    if rows_b and rows_b[0] != header:
        return FileResult(a.name, DIFFERENT, f"header differs: {header} vs {rows_b[0]}")

    cells = numeric = beyond = 0
    max_diff = 0.0
    columns = set()
    examples = []
    for r, (row_a, row_b) in enumerate(zip(rows_a, rows_b)):
        if row_a == row_b:
            continue
        if len(row_a) != len(row_b):
            return FileResult(a.name, DIFFERENT, f"line {r + 1} has {len(row_a)} fields vs {len(row_b)}")
        for c, (x, y) in enumerate(zip(row_a, row_b)):
            if x == y:
                continue
            cells += 1
            column = header[c] if c < len(header) else str(c)
            columns.add(column)
            fx, fy = _as_float(x), _as_float(y)
            if fx is not None and fy is not None and not (math.isnan(fx) or math.isnan(fy)):
                numeric += 1
                diff = abs(fx - fy)
                max_diff = max(max_diff, diff)
                is_beyond = diff > tolerance
            else:
                is_beyond = True
            beyond += is_beyond
            if (is_beyond or tolerance == 0) and len(examples) < MAX_EXAMPLES:
                examples.append(f"line {r + 1}, column '{column}': {x!r} vs {y!r}")

    if cells == 0:
        return FileResult(a.name, WITHIN_TOLERANCE, "bytes differ but every cell is equal (formatting or line endings)")
    summary = f"{cells} cell(s) differ in column(s) {sorted(columns)}"
    if numeric:
        summary += f"; largest numeric gap {max_diff:.3g}"
    if beyond == 0:
        return FileResult(a.name, WITHIN_TOLERANCE, summary + f" (all within tolerance {tolerance:g})")
    return FileResult(a.name, DIFFERENT, summary, examples)


def compare_bytes(a: Path, b: Path) -> FileResult:
    size_a, size_b = a.stat().st_size, b.stat().st_size
    offset = 0
    with open(a, "rb") as fa, open(b, "rb") as fb:
        while True:
            chunk_a, chunk_b = fa.read(1 << 16), fb.read(1 << 16)
            if chunk_a != chunk_b:
                for i, (x, y) in enumerate(zip(chunk_a, chunk_b)):
                    if x != y:
                        offset += i
                        break
                else:
                    offset += min(len(chunk_a), len(chunk_b))
                break
            if not chunk_a:
                break
            offset += len(chunk_a)
    return FileResult(a.name, DIFFERENT, f"first difference at byte {offset} (sizes {size_a} vs {size_b})")


def compare_text(a: Path, b: Path) -> FileResult:
    try:
        lines_a = a.read_text(encoding="utf-8").splitlines()
        lines_b = b.read_text(encoding="utf-8").splitlines()
    except UnicodeDecodeError:
        return compare_bytes(a, b)
    for i, (x, y) in enumerate(zip(lines_a, lines_b)):
        if x != y:
            return FileResult(a.name, DIFFERENT, f"first difference at line {i + 1}", [f"{x[:120]!r} vs {y[:120]!r}"])
    if len(lines_a) != len(lines_b):
        return FileResult(a.name, DIFFERENT, f"line count differs: {len(lines_a)} vs {len(lines_b)}")
    return FileResult(a.name, WITHIN_TOLERANCE, "bytes differ but every line is equal (line endings)")


def compare_files(a: Path, b: Path, tolerance: float = 0.0) -> FileResult:
    if sha256(a) == sha256(b):
        return FileResult(a.name, IDENTICAL)
    delimiter = TABLE_SUFFIXES.get(a.suffix.lower())
    if delimiter:
        return compare_tables(a, b, delimiter, tolerance)
    return compare_text(a, b)


def _files(root: Path) -> dict:
    return {p.relative_to(root).as_posix(): p for p in sorted(root.rglob("*")) if p.is_file()}


def compare_paths(a: Path, b: Path, tolerance: float = 0.0) -> list:
    """Compare two files, or two directories file by file."""
    if a.is_file() and b.is_file():
        return [compare_files(a, b, tolerance)]
    if not (a.is_dir() and b.is_dir()):
        return [FileResult(a.name, DIFFERENT, "one side is a file and the other is a directory or missing")]
    files_a, files_b = _files(a), _files(b)
    results = []
    for name in sorted(set(files_a) | set(files_b)):
        if name not in files_a or name not in files_b:
            side = "second" if name not in files_b else "first"
            results.append(FileResult(name, DIFFERENT, f"missing from the {side} run"))
            continue
        result = compare_files(files_a[name], files_b[name], tolerance)
        result.name = name
        results.append(result)
    return results
