---
name: traffic-saver
description: Save upload traffic during iterative visual review, large log analysis, text or code revision checks and repeated tool output. Use for 节省流量、截图对比、反复审稿、大日志排查. Keep reasoning quality and verification intact.
---

# Traffic Saver

**Quality and speed come first.** Skip extra processing for small inputs, one-off reads, uncertain gains or time-critical work. Keep model, effort, speed tier, parallelism, context and tests as required. Never change settings. Inspect originals whenever a shortcut could affect a decision.

Choose only the relevant option below. Run scripts relative to this skill with actual file paths. Use a private local scratch directory for copies. On missing dependencies, errors, incomplete output, no size benefit or a fallback flag, use the source or an appropriate native tool. No retry loops.

## Keep all relevant information

- Text or code revisions with an already reviewed baseline: run `python scripts/changes.py BEFORE AFTER`. Quoted lines preserve whitespace and endings. Exit 1 means use originals. Confirm the baseline and constraints are still in context. After a handoff, compaction or version change, reopen relevant originals. Check units, defaults, callers and story continuity outside the edited lines. Never clear history or alter memory for savings.
- Repetitive UTF-8 logs: run `python scripts/repeats.py LOG`. Only complete=true gives all lines as ordered [count, line] runs. Add --numbered for [first line, count, line]. Check the exit status of the underlying task. For navigation in large logs use `python scripts/excerpt.py LOG --match error --match warn --match fail --context 3`. Look beyond keywords. Investigate gaps, omitted_hits and clipped lines before concluding.
- For repeated screenshot review use `python scripts/preview.py diff BEFORE AFTER --out DIR`. Add --regions for distant changes. Inspect every changed pair, expand --pad for labels and check original layouts and behavior. Matching pixels say nothing about metadata or interaction.
- For full-size plain PNGs in a WebP-capable viewer, `python scripts/lossless.py FILE --out DIR` verifies every decoded RGBA pixel. Skip for color, metadata, editing inputs or delivery. For native detail use `python scripts/preview.py crop FILE --box X Y WIDTH HEIGHT --out DIR` in EXIF-oriented pixels.

## Navigate without losing evidence

Use `python scripts/preview.py images A B --out DIR` for a numbered overview or `python scripts/preview.py video CLIP --frames 6 --out DIR` to locate segments. Overviews are lossy. Verify details on originals, review continuous footage and audio for timing, and preserve source fidelity in final outputs.

For large tables, run the required checks on every relevant row locally and return counts plus exceptions. For browser work, use concise page text for structure and actual visuals for appearance. Keep full diagnostics locally. Share paths, timecodes and verified findings across tasks, retaining enough original context for independent review. Never force a new chat or paste large binary strings.

`python scripts/measure.py A B --compare COPY` compares local bytes only. Verify matching sources and questions before reusing conclusions. Helpers cannot control uploads, chat history or billing. Keep private material out of public outputs.
