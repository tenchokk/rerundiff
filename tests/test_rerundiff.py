import sys
from pathlib import Path

from rerundiff.cli import main
from rerundiff.compare import DIFFERENT, IDENTICAL, WITHIN_TOLERANCE, compare_files, compare_paths

SCRIPT = str(Path(__file__).parent.parent / "examples" / "flaky_model.py")


def write(path, text):
    # write_bytes keeps "\n" / "\r\n" exactly as given; write_text(newline=) needs Python 3.10+
    path.write_bytes(text.encode("utf-8"))
    return path


def test_identical_files(tmp_path):
    a = write(tmp_path / "a.csv", "id,p\n1,0.5\n")
    b = write(tmp_path / "b.csv", "id,p\n1,0.5\n")
    assert compare_files(a, b).status == IDENTICAL


def test_csv_reports_first_differing_cell(tmp_path):
    a = write(tmp_path / "a.csv", "id,p\n1,0.5\n2,0.25\n3,0.1\n")
    b = write(tmp_path / "b.csv", "id,p\n1,0.5\n2,0.26\n3,0.1\n")
    result = compare_files(a, b)
    assert result.status == DIFFERENT
    assert "1 cell(s)" in result.summary
    assert result.examples == ["line 3, column 'p': '0.25' vs '0.26'"]


def test_tolerance_accepts_float_noise_only(tmp_path):
    a = write(tmp_path / "a.csv", "id,p,label\n1,0.5000001,x\n")
    b = write(tmp_path / "b.csv", "id,p,label\n1,0.5000002,x\n")
    assert compare_files(a, b, tolerance=1e-6).status == WITHIN_TOLERANCE
    c = write(tmp_path / "c.csv", "id,p,label\n1,0.5000001,y\n")
    assert compare_files(a, c, tolerance=1e-6).status == DIFFERENT


def test_line_endings_are_not_a_real_difference(tmp_path):
    a = write(tmp_path / "a.csv", "id,p\n1,0.5\n")
    b = write(tmp_path / "b.csv", "id,p\r\n1,0.5\r\n")
    assert compare_files(a, b).status == WITHIN_TOLERANCE


def test_row_count_difference(tmp_path):
    a = write(tmp_path / "a.csv", "id\n1\n2\n")
    b = write(tmp_path / "b.csv", "id\n1\n")
    assert "row count" in compare_files(a, b).summary


def test_binary_difference_offset(tmp_path):
    (tmp_path / "a.bin").write_bytes(b"\xff\x00\x01\x02")
    (tmp_path / "b.bin").write_bytes(b"\xff\x00\x09\x02")
    result = compare_files(tmp_path / "a.bin", tmp_path / "b.bin")
    assert result.status == DIFFERENT and "byte 2" in result.summary


def test_directories_report_missing_files(tmp_path):
    for name in ("a", "b"):
        (tmp_path / name).mkdir()
        write(tmp_path / name / "same.txt", "hello\n")
    write(tmp_path / "a" / "only.txt", "x\n")
    statuses = {r.name: r.status for r in compare_paths(tmp_path / "a", tmp_path / "b")}
    assert statuses == {"only.txt": DIFFERENT, "same.txt": IDENTICAL}


def test_run_detects_unseeded_script(tmp_path):
    out = str(tmp_path / "pred.csv")
    base = ["run", "--quiet", "-o", out, "--", sys.executable, SCRIPT, "--out", out]
    assert main(base) == 1
    assert main(base + ["--seed", "3"]) == 0


def test_run_reports_failing_command(tmp_path):
    out = str(tmp_path / "pred.csv")
    assert main(["run", "--quiet", "-o", out, "--", sys.executable, "-c", "raise SystemExit(3)"]) == 2
