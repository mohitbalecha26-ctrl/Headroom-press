# Contributing

Thanks for helping! This is a small, focused tool — contributions that keep
it small and honest are the most welcome.

## Setup

```bash
git clone https://github.com/mohitbalecha26-ctrl/headroom-press
cd headroom-press
pip install -e .
python -m unittest discover -s tests -v
```

## Ground rules

- **No heavy dependencies.** Pure stdlib + tiktoken is the whole point.
  A PR adding torch/transformers will be declined, however good it is.
- **Deterministic output.** Same input + same ratio = same output, always.
- **Honest headers.** If your change drops data, the output header must say
  what was dropped. Silent loss is a bug.
- **Tests with every change.** Add a test that fails before your fix and
  passes after.
- Real-world examples beat synthetic ones: if you found a file where the
  press kept the wrong lines, open an issue with a (sanitised) sample.

## Pull requests

Small, single-purpose PRs get merged fastest. Describe *what file* motivated
the change and the before/after token counts if relevant.
