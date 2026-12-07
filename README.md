# rerundiff

Run your script two (or more) times and see whether the output comes out the same every time. If it doesn't, `rerundiff` tells you **where** the difference is: which file, which line, which column.

The "it gave the same result on my machine" problem is very common in ML. You forgot to set a seed, the order of a `set` changed, the DataLoader workers shuffled differently, or some GPU op turned out to be non-deterministic. The result: regenerate your submission and the score moves, and a reviewer can't reproduce your number. Running things twice by hand and then using `diff` is tedious, and for CSVs the `diff` output is even harder to read. This tool does the same job in one command.

## Install

```bash
git clone https://github.com/tenchokk/rerundiff.git
cd rerundiff
pip install .
```

Requires Python 3.9+. No third-party dependencies, standard library only.

## Usage

### Running a command repeatedly

```bash
rerundiff run -o submission.csv -- python train.py --config base.yaml
```

Write your command as-is after `--`. Pass the file or folder the command writes with `-o`; if there are multiple outputs, repeat `-o`.

| Option | What it does |
|---|---|
| `-o, --output PATH` | Output file or directory (required, repeatable) |
| `-n, --runs N` | How many times to run (default 2) |
| `--tol X` | Absolute tolerance for numeric cells in CSV/TSV |
| `--keep DIR` | Keep a copy of each run's outputs in this folder |
| `--quiet` | Hide the command's own output |

### Comparing two existing files

```bash
rerundiff compare run_a/submission.csv run_b/submission.csv --tol 1e-6
```

You can also pass two folders; then files are matched by name.

## Example

The repo includes a small script that writes different predictions every time because it has no seed:

```bash
rerundiff run -o predictions.csv -- python examples/flaky_model.py
```

```
run 1/2: python examples/flaky_model.py
  finished in 0.1s
run 2/2: python examples/flaky_model.py
  finished in 0.1s

run 1 vs run 2
  [DIFF] predictions.csv: 208 cell(s) differ in column(s) ['label', 'score']; largest numeric gap 0.0694
         line 2, column 'score': '0.103031' vs '0.088772'
         line 3, column 'score': '0.406183' vs '0.425322'
         line 4, column 'score': '0.738049' vs '0.720616'
         line 5, column 'score': '0.177690' vs '0.157534'
         line 6, column 'score': '0.495837' vs '0.499624'

result: NOT deterministic
```

After passing a seed:

```bash
rerundiff run -o predictions.csv -- python examples/flaky_model.py --seed 42
```

```
run 1 vs run 2
  [SAME] predictions.csv

result: deterministic
```

## Reading the output

| Tag | Meaning |
|---|---|
| `SAME` | Both files are byte-for-byte identical |
| `NEAR` | The bytes differ, but the content is the same (line endings), or all numeric gaps are within `--tol` |
| `DIFF` | There is a real difference; the first few differing cells are shown as examples |

`--tol` applies only to numbers. If a label or text cell changed, it is always `DIFF`, no matter the tolerance. This is intentional: a `1e-7` difference in a score can be float noise, but `ham` turning into `spam` is not noise.

CSV and TSV are compared cell by cell. For other text files the first differing line is shown, and for binary files (model weights and the like) the first differing byte offset.

## Exit codes

| Code | Meaning |
|---|---|
| 0 | Outputs match |
| 1 | Outputs differ |
| 2 | The command failed, no output was produced, or the arguments were wrong |

To use it in CI, this is all you need:

```yaml
- run: rerundiff run --quiet -o submission.csv -- python solution.py
```

## Common causes of non-determinism

If the tool says `NOT deterministic`, check these first:

- Whether seeds are set for all three: `random`, `numpy`, and your framework (PyTorch / TensorFlow)
- Whether you depend on order while iterating over a `set` or `dict` (try fixing `PYTHONHASHSEED`)
- Whether the results of `os.listdir` / `glob` are sorted
- Worker seeds in a DataLoader with `num_workers > 0`
- On GPU, `torch.use_deterministic_algorithms(True)` and cuDNN benchmark turned off
- Thread count and `deterministic` flags in multi-threaded tree libraries (LightGBM, XGBoost)

## Limitations

- The tool tells you *where* the output changed, not *why* it changed in the code. Finding the cause is still your job; you just start in the right place.
- If the output file contains a timestamp or run id, it will always be `DIFF`. Remove such columns from the output or write them to a separate file.
- Runs execute one after another, not in parallel. For long training jobs, check on small data first.
- CSVs are read fully into memory.

## Development

```bash
pip install -e ".[dev]"
pytest
```

If you find a bug or want support for a new file format, open an issue or send a pull request directly.

## License

MIT. See [LICENSE](LICENSE) for details.
