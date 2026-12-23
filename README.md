# headroom-press

**Feed your AI 60% fewer tokens — without losing the shape of your data.**

`headroom-press` squeezes big JSON dumps, logs, reports and transcripts down
to a shorter, still-readable version *before* they hit an LLM context window.
No model download, no GPU, no API key, no network. Pure Python + tiktoken,
runs in seconds on a laptop CPU.

```bash
pip install headroom-press
headroom-press big_dump.json pressed.txt
# headroom: big_dump.json -> pressed.txt
# mode: json (tiktoken cl100k_base)
# tokens: 315745 -> 120024 (saved 62.0%)
# bytes: 889120 -> 338204
# time: 2.7s
```

## Why not just truncate?

Blind truncation keeps the first N characters and throws away the rest —
including the one error line at the end of your log. headroom-press is
*extractive*, not destructive:

- **JSON mode** — parses the file, keeps an evenly-spaced representative
  sample of long arrays (first item always kept), removes exact duplicates
  (with counts), truncates over-long strings with a `[+N chars]` marker, and
  prints a header saying exactly what was omitted.
- **Text mode** — dedupes repeated lines (`[xN]` marker), scores lines by
  TF-IDF centrality, keeps the most representative lines up to your token
  budget, and restores the original order. Headings, first/last lines, and
  lines carrying IDs, numbers or URLs get a bonus — they're usually the
  lines you actually need.
- **Small files** (< 2,000 tokens) pass through untouched.
- **Your original file is never modified.** The pressed output tells you
  what it dropped; pull exact items from the original when you need them.

## Measured results

Real files from daily production use (token counts: tiktoken `cl100k_base`,
the same counter the tool prints):

| File | Mode | Tokens before | After | Saved | Time |
|---|---|---:|---:|---:|---:|
| Saved-posts JSON export (1,570 items) | JSON | 315,745 | 120,024 | **62.0%** | 2.7s |
| Saved-posts JSON export (1,651 items) | JSON | 328,677 | 137,567 | **58.1%** | ~4s |
| Master JSON dump (2.99 MB) | JSON | 741,295 | 252,624 | **65.9%** | 6.4s |
| Daily log / report (538 KB) | Text | 175,603 | 69,624 | **60.4%** | 2.2s |

Need it tighter? `--ratio 0.25` on the daily log: 175,603 → 43,551 tokens
(**75.2% saved**).

## Usage

```bash
headroom-press <input> <output> [--ratio 0.40]
```

- `--ratio` = fraction of input tokens to keep (default `0.40` ≈ 60% saving).
- Environment: `HEADROOM_RATIO`, `HEADROOM_MAX_STR` (string truncation
  length, default 120), `HEADROOM_MAX_LINE` (default 300).
- As a library:

```python
from headroom_press.core import compress_json, compress_text, count_tokens

pressed = compress_text(open("server.log").read(), ratio=0.4)
```

## When to use it

- Pasting a huge API response / export into ChatGPT, Claude or any agent
- Letting an AI agent read logs, reports or transcripts without burning its
  context (or your bill) on repetition
- CI artifacts, scraped datasets, chat exports — anything big and repetitive

## When not to

- You need *every* record (billing, legal, exact diffs) — press for
  orientation, then read the original for the exact item.
- Already-small files — it passes them through, so no harm, just no gain.

## How it compares

Neural compressors (e.g. LLMLingua) can squeeze harder, but they need
transformers + torch (multi-GB) and are slow without a GPU. headroom-press
trades a few percent of compression for: zero downloads, CPU-only, seconds
per file, deterministic output, and a header that honestly states what was
omitted.

## Contributing

Good first issues are listed in [GOOD_FIRST_ISSUES.md](GOOD_FIRST_ISSUES.md).
See [CONTRIBUTING.md](CONTRIBUTING.md). Issues and PRs welcome — especially
real-world files where the press kept the wrong lines.

## License

MIT — see [LICENSE](LICENSE).
