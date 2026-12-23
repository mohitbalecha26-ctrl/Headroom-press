# Good first issues

New here? Each of these is self-contained and mergeable on its own.
Comment on the issue before starting so two people don't build the same thing.

1. **stdin/stdout support** — `cat big.json | headroom-press - -` should read
   stdin and write stdout (stats to stderr). Small change in `core.main()`.
2. **`--json-stats` flag** — print the stats block as one JSON line for
   scripts/agents to parse.
3. **CSV/TSV mode** — header row always kept, evenly-spaced row sample,
   duplicate-row counts, same honest-header style as JSON mode.
4. **Markdown-aware text mode** — never drop code fences' opening/closing
   lines; keep table header rows with their separator line.
5. **Windows path test** — verify CLI works with backslash paths and CRLF
   input; add a test with `\r\n` line endings.
6. **Ratio guard test** — `--ratio` outside 0.05–0.95 is clamped; add tests
   pinning that behaviour.
7. **Example gallery** — add a real (sanitised) before/after pair under
   `examples/` with token counts, e.g. a GitHub API response or nginx log.
8. **Hindi/Devanagari text test** — the scorer already tokenises Devanagari;
   add a test proving headings + key lines survive a Hindi report press.
