# test-kaggriculture

Kaggriculture competition agent. Current state & architecture: [AI_CONTEXT.md](../AI_CONTEXT.md).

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
