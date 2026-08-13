# test-kaggriculture

Kaggriculture competition agent. Full documentation in [docs/README.md](docs/README.md).

## Layout

- `src/` - agent source code (main.py is the entry point)
- `tests/` - benchmark tooling
- `docs/` - documentation
- `submissions/` - ready-to-submit archives

## Quick start

```bash
pip install -r requirements.txt
python -m tests.test_benchmark --games 5 --days 30   # or: python tests/test_benchmark.py
```
