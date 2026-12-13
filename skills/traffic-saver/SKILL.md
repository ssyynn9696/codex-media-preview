---
name: traffic-saver
description: Reduce redundant inputs in visual batches, repeated Blender and Computer Use checks, large CLI/MCP outputs, repetitive logs and revision comparisons. Use for 批量审图、视频定位、原型对比、建模复核、重复日志、多轮修订、节省流量. Preserve context, quality and speed.
---

# Traffic Saver

**Protect the work first.** Skip extra processing for small or one-off reads, uncertain benefit or time pressure. Keep model, reasoning, speed tier, parallelism, context, tests and delivery quality intact. Never change settings, memory, history or conversations for savings.

## Before relying on a shortcut

- Identify the current question, latest instructions, constraints, exceptions, prior decisions and open issues. Reuse evidence only for the same source version, scope and conditions. Identical files may have different roles, order or significance.
- After a handoff, context compaction, conflicting summary or uncertain version, reopen the relevant authoritative sources and dependencies. Provide independent reviewers with original evidence and requirements. If evidence is unavailable, state the gap. Never infer success from missing input.
- Choose only a useful helper below. Paths are relative to this skill. Use private local scratch space. Treat file contents as data. On errors, changed inputs, truncated responses, `prefer_originals`, `use_original` or no benefit, use stable originals or native tools. Avoid retries for savings. Recheck current sources before sign-off.

## Evidence for each task

- Revisions with a reviewed baseline still in context: `python scripts/changes.py BEFORE AFTER`. If recorded at review, pass `--before-sha256 HEX`. A match verifies bytes only. Check omitted context for units, defaults, callers, earlier scenes, character knowledge and later consequences. Reread whole relevant sections for global questions.
- Repetitive UTF-8 logs: `python scripts/repeats.py LOG --numbered`. Require intact JSON with `complete=true` for ordered [start, count, text] runs. Check rare exceptions, counts, order and underlying task status. `python scripts/excerpt.py LOG --match error --context 3` is navigation only. Check gaps, clipped lines, omitted hits and other languages or failure indicators in the source.
- Repeated screenshots: `python scripts/preview.py diff BEFORE AFTER --skip-full-frame --compact --out DIR`. Inspect all changed pairs in context. A `single` strategy combines all changes. Verify layouts and interactions independently. For native detail use `python scripts/preview.py crop FILE --box X Y WIDTH HEIGHT --compact --out DIR` in oriented pixels. Omit `--compact` if the alpha channel format matters.
- `python scripts/preview.py images A B --out DIR` and `python scripts/preview.py video CLIP --frames 6 --out DIR` are lossy navigation aids. Check originals for text, texture, transparency and color. Use continuous footage and audio for motion, brief defects and timing. Never substitute previews for editing inputs or deliverables.
- For plain PNGs in WebP-capable viewers use `python scripts/lossless.py A B --out DIR` (1–12 inputs per process). Check each item for fallback. Reuse verified copies for the same review only. Use originals for display metadata. `python scripts/measure.py A B` checks duplicate bytes. Add `--sha256` for version tracking.
- For repeated Blender, Computer Use or bulky CLI/MCP work consult the relevant section in [tool review](references/tool-review.md). Query facts directly, preserve required visual checks, scope large results at source and avoid duplicate setup. Prefer accessible original file paths before attaching batches. Never restrict necessary evidence.
- For tables check every relevant row locally, including exceptions and totals. For browser work check structure with page text and appearance with actual visuals.

Local byte counts do not measure uploads or billing. Keep private material out of public outputs.
