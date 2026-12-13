---
name: traffic-saver
description: Reduce avoidable Codex traffic when comparing local screenshots or prototypes, reviewing batches of images or video, inspecting large logs or diffs, or planning a media-heavy handoff. Use for bandwidth-conscious review or requests to save upload data, 节省流量, 截图对比, 视频抽帧, 大日志排查. Keep the original quality, reasoning and review requirements.
---

# Traffic Saver

**Preserve accuracy, quality and completion speed.** Skip any optimization that could hide relevant evidence or add needless work. Keep the requested model, reasoning effort, speed tier, independent reviewers and tests. Go straight to original inputs when necessary. Do not change network settings, client configuration or personal instructions.

## Choose the smallest sufficient view

Run helpers from this skill's directory, using the task's actual paths. Put generated copies under a private local scratch directory outside deliverables. Replace the sample paths. Use Python 3.10+, Pillow 10.1+ for images, and FFmpeg with ffprobe for video. If dependencies are missing, use available local equivalents or inspect the source directly.

- For exact duplicates, compare local bytes once with `python scripts/measure.py A B C`. The result uses 1-based input positions. Reuse prior findings only when the source and question match.
- For a rough visual survey, run `python scripts/preview.py images A.png B.png --out SCRATCH`. View the returned preview once if useful. Up to 12 inputs per sheet. Tiles use input numbers. A single small original may already be cheaper.
- For repeated UI revisions, use `python scripts/preview.py diff before.png after.png --out SCRATCH`. Inspect both PNG crops in input order. If the label or surrounding layout is unclear, enlarge --pad or open the originals before naming the changed element. An empty change box means decoded RGBA pixels matched. Check profiles, behavior, layout at other sizes and accessibility separately where relevant.
- For local detail, use `python scripts/preview.py crop A.png --box X Y WIDTH HEIGHT --out SCRATCH` in EXIF-oriented original pixels. If coordinates are uncertain, look at the original. Crops discard metadata and color profiles.
- For navigation through a video, run `python scripts/preview.py video clip.mp4 --frames 6 --out SCRATCH`. Check the original continuous segments and audio for timing, cuts, motion, dialogue and synchronization. Samples cannot rule out isolated defects.
- For large UTF-8 text, start with a file list or diff stat. Use `python scripts/excerpt.py build.log --match "error" --match "warn" --match "fail" --context 3` or omit the match for head and tail. Search terms are hints. Check overall status, other languages and domain-specific diagnostics before reporting success. Gaps, clipped lines or unexamined matches require expanding the relevant range before drawing conclusions. Read full functions, dependencies and tests whenever needed. Excerpts can contain sensitive information. Keep private data out of shared outputs.

## Finish with full evidence

Use previews only for triage. For lettering, color, fine texture, lossless comparisons, editing inputs and final review, use the appropriate originals at the required fidelity. Keep the source untouched. Do not substitute review copies for deliverables.

For large parallel tasks, share relevant paths, timestamps, changed regions and decisions instead of redundant attachments. Pass full context whenever needed. Avoid pasting binary data as text. Preserve continuity and keep working through verification. Never force a new chat or truncate an important review.

When asked to measure, run `python scripts/measure.py A B --compare PREVIEW` on explicit files. Report local file bytes only. Avoid inferring billed traffic or claiming a cache hit saved an upload. The helpers do not control client request construction or material the user already attached.
