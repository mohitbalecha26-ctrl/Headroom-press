#!/usr/bin/env python3
"""headroom-press core — lightweight extractive compressor.

Pure stdlib + tiktoken (for cl100k token counts). No model download, no
network at runtime, CPU-only.

Contract:
  * Input: any big payload (JSON dump / log / report / transcript).
  * Output: a SHORTER, still readable/useful version — structure + representative
    samples + counts — NOT a blind truncation. The original file stays on disk;
    pull exact items from it when needed.
  * Stats on stdout: tokens before -> after (saved %).

Modes:
  * JSON: parse, then keep an evenly-spaced representative sample of long
    homogeneous arrays (first item always kept), truncate long strings,
    drop exact-duplicate array items (counted), emit compact JSON with a
    header/footer stating what was omitted.
  * Text: dedupe repeated lines, score lines by TF-IDF centrality, keep the
    top lines up to the token budget, restore original order. Headings,
    first/last lines and lines with IDs/numbers/URLs are always kept.

Usage:
  headroom-press <in> <out> [--ratio 0.40]
  Ratio = fraction of input tokens to keep (default 0.40 -> ~60% saving).
  Env: HEADROOM_RATIO overrides the default; HEADROOM_MAX_STR sets the
  string-truncation length (default 120 chars).
"""
import json
import math
import os
import re
import sys
import time

DEFAULT_RATIO = float(os.environ.get("HEADROOM_RATIO", "0.40"))
MAX_STR = int(os.environ.get("HEADROOM_MAX_STR", "120"))
MAX_LINE = int(os.environ.get("HEADROOM_MAX_LINE", "300"))

# --- token counting -------------------------------------------------------
try:
    import tiktoken
    _ENC = tiktoken.get_encoding("cl100k_base")

    def count_tokens(s):
        return len(_ENC.encode(s))

    TOKEN_METHOD = "tiktoken cl100k_base"
except Exception:
    def count_tokens(s):
        return max(1, len(s) // 4)

    TOKEN_METHOD = "chars/4 estimate (tiktoken unavailable)"


def trunc_str(s, limit=MAX_STR):
    if len(s) <= limit:
        return s
    return s[:limit] + "\u2026[+%d chars]" % (len(s) - limit)


# --- JSON mode ------------------------------------------------------------
def json_estimate_tokens(obj):
    return count_tokens(json.dumps(obj, ensure_ascii=False, separators=(",", ":")))


def compress_json_value(obj, budget_tokens):
    """Return (compressed_obj, tokens_used). Budget-aware sampling of arrays."""
    if isinstance(obj, dict):
        out = {}
        used = 2
        notes = []
        for k, v in obj.items():
            cv, t, note = compress_json_value(v, max(0, budget_tokens - used))
            out[k] = cv
            used += t + count_tokens(str(k)) + 1
            if note:
                notes.append("%s: %s" % (k, note))
        return out, used, ("; ".join(notes) if notes else None)
    if isinstance(obj, list):
        n = len(obj)
        if n == 0:
            return obj, 2, None
        # Dedup identical items (exact JSON equality), keep counts.
        seen = {}
        order = []
        for it in obj:
            key = json.dumps(it, ensure_ascii=False, sort_keys=True)
            if key in seen:
                seen[key] += 1
            else:
                seen[key] = 1
                order.append(it)
        dup_note = None
        if len(order) < n:
            dup_note = "%d duplicate items removed (kept %d unique)" % (n - len(order), len(order))
        items = order
        n = len(items)
        if n <= 12:
            out, used = [], 2
            for it in items:
                cv, t, _note = compress_json_value(it, max(0, budget_tokens - used))
                out.append(cv)
                used += t + 1
            return out, used, dup_note
        # Long homogeneous array: sample evenly to fit the budget.
        # Probe evenly-spaced items (not just the first ones) so the
        # per-item cost estimate is representative of the whole array.
        probe_idx = sorted(set([0] + [round(i * (n - 1) / 9) for i in range(1, 10)]))
        sample_cost = 0
        for i in probe_idx:
            sample_cost += json_estimate_tokens(compress_json_value(items[i], 10 ** 9)[0]) + 1
        per_item = max(1, sample_cost // len(probe_idx))
        keep = int(max(4, min(n, budget_tokens // max(1, per_item))))
        if keep >= n:
            keep = n
        idx = sorted(set([0] + [round(i * (n - 1) / (keep - 1)) for i in range(1, keep)])) if keep > 1 else [0]
        out, used = [], 2
        for i in idx:
            cv, t, _note = compress_json_value(items[i], max(0, budget_tokens - used))
            out.append(cv)
            used += t + 1
        note = "sampled %d of %d items (evenly spaced, first kept)" % (len(out), n)
        if dup_note:
            note += "; " + dup_note
        return out, used, note
    if isinstance(obj, str):
        s = trunc_str(obj)
        return s, count_tokens(s), None
    return obj, count_tokens(json.dumps(obj, ensure_ascii=False)), None


def compress_json(text, ratio):
    data = json.loads(text)
    in_tokens = count_tokens(text)
    budget = int(in_tokens * ratio)
    if isinstance(data, list):
        total = len(data)
        sample, used, note = compress_json_value(data, budget)
        header = [
            "# headroom JSON press",
            "# items: %d total, %d shown (%s)" % (total, len(sample), note or "all shown"),
            "# target: keep ~%.0f%% of input tokens (%d in)" % (ratio * 100, in_tokens),
            "# original file unchanged — pull exact items from it when needed",
        ]
        # One compact-JSON object per line: readable, grep-able, and the
        # token cost matches the sampler's compact estimate (indent=1
        # pretty-printing used to overshoot the budget by ~10%).
        item_lines = []
        for j, it in enumerate(sample):
            suffix = "," if j < len(sample) - 1 else ""
            item_lines.append(json.dumps(it, ensure_ascii=False, separators=(",", ":")) + suffix)
        body = "[\n" + "\n".join(item_lines) + "\n]"
        return "\n".join(header) + "\n" + body + "\n"
    comp, _, _ = compress_json_value(data, budget)
    body = json.dumps(comp, ensure_ascii=False, separators=(",", ":"), indent=1)
    header = [
        "# headroom JSON press",
        "# target: keep ~%.0f%% of input tokens (%d in)" % (ratio * 100, in_tokens),
        "# original file unchanged — pull exact items from it when needed",
    ]
    return "\n".join(header) + "\n" + body + "\n"


# --- text mode ------------------------------------------------------------
STOP = set("""a an the and or but if then else when at by for with about into through
after over between out against during without before under around among is am are
was were be been being have has had do does did will would shall should can could
may might must i you he she it we they this that these those there here what which
who whom how why not no yes so as of to in on from up down per via etc more most
other some any all each few own same too very just also than then once""".split())


def split_lines(text):
    lines = []
    for raw in text.splitlines():
        line = raw.rstrip()
        if line:
            lines.append(line)
    return lines


def score_lines(lines):
    n = len(lines)
    doc_freq = {}
    tokenized = []
    word_re = re.compile(r"[A-Za-z0-9_\u0900-\u097F]{3,}")
    for line in lines:
        words = [w.lower() for w in word_re.findall(line)]
        words = [w for w in words if w not in STOP]
        tokenized.append(words)
        for w in set(words):
            doc_freq[w] = doc_freq.get(w, 0) + 1
    idf = {w: math.log((n + 1) / (df + 0.5)) + 1.0 for w, df in doc_freq.items()}
    scores = []
    for i, (line, words) in enumerate(zip(lines, tokenized)):
        if not words:
            scores.append(0.0)
            continue
        s = sum(idf.get(w, 1.0) for w in words) / math.sqrt(len(words))
        if re.match(r"^#{1,4}\s", line) or (line.isupper() and len(line) < 80):
            s += 8.0  # headings
        if re.search(r"\d{4,}|https?://|@[A-Za-z0-9_]+|#\w+", line):
            s += 3.0  # IDs, numbers, links, handles
        if i < 2 or i >= n - 2:
            s += 6.0  # lead + tail
        scores.append(s)
    return scores


def compress_text(text, ratio):
    in_tokens = count_tokens(text)
    budget = int(in_tokens * ratio)
    lines = split_lines(text)
    if not lines:
        return text
    # Dedupe exact repeats (keep first, mark count).
    seen = {}
    uniq = []
    for line in lines:
        if line in seen:
            seen[line] += 1
        else:
            seen[line] = 1
            uniq.append(line)
    lines = ["%s [x%d]" % (ln, seen[ln]) if seen[ln] > 1 else ln for ln in uniq]
    # Truncate very long lines.
    lines = [ln if len(ln) <= MAX_LINE else ln[:MAX_LINE] + "\u2026[+%d chars]" % (len(ln) - MAX_LINE)
             for ln in lines]
    scores = score_lines(lines)
    order = sorted(range(len(lines)), key=lambda i: -scores[i])
    kept = set()
    used = 0
    for i in order:
        t = count_tokens(lines[i]) + 1
        if used + t > budget and kept:
            continue
        kept.add(i)
        used += t
        if used >= budget:
            break
    kept_idx = sorted(kept)
    header = [
        "# headroom text press",
        "# lines: %d total, %d kept (TF-IDF centrality, original order restored)" % (len(lines), len(kept_idx)),
        "# target: keep ~%.0f%% of input tokens (%d in)" % (ratio * 100, in_tokens),
        "# original file unchanged — pull exact lines from it when needed",
    ]
    return "\n".join(header) + "\n" + "\n".join(lines[i] for i in kept_idx) + "\n"


# --- main -----------------------------------------------------------------
def main():
    if len(sys.argv) < 3:
        print("usage: compress_file.py <in> <out> [--ratio 0.40]", file=sys.stderr)
        return 2
    src, dst = sys.argv[1], sys.argv[2]
    ratio = DEFAULT_RATIO
    if "--ratio" in sys.argv:
        try:
            ratio = float(sys.argv[sys.argv.index("--ratio") + 1])
        except Exception:
            pass
    ratio = min(0.95, max(0.05, ratio))
    t0 = time.time()
    with open(src, "r", encoding="utf-8", errors="replace") as f:
        text = f.read()
    in_tokens = count_tokens(text)
    in_bytes = len(text.encode("utf-8", "replace"))
    if in_tokens < 2000:
        # Too small to press — copy through, still report.
        out_text = text
        mode = "passthrough (under 2000 tokens)"
    else:
        try:
            json.loads(text)
            out_text = compress_json(text, ratio)
            mode = "json"
        except Exception:
            out_text = compress_text(text, ratio)
            mode = "text"
    with open(dst, "w", encoding="utf-8") as f:
        f.write(out_text)
    out_tokens = count_tokens(out_text)
    out_bytes = len(out_text.encode("utf-8"))
    saved = 100.0 * (1 - out_tokens / max(1, in_tokens))
    dt = time.time() - t0
    print("headroom: %s -> %s" % (src, dst))
    print("mode: %s (%s)" % (mode, TOKEN_METHOD))
    print("tokens: %d -> %d (saved %.1f%%)" % (in_tokens, out_tokens, saved))
    print("bytes: %d -> %d" % (in_bytes, out_bytes))
    print("time: %.1fs" % dt)
    return 0


if __name__ == "__main__":
    sys.exit(main())
