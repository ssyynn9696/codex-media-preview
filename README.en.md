# Traffic Saver for Codex

[中文说明](README.md) · [Skill](skills/traffic-saver) · [MIT license](LICENSE)

Review visual changes and long logs using small local inputs when they contain enough evidence. Keep originals for verification. A changed label might need only a small crop. A typography review, timing check or color decision may require the entire source.

**Quality comes first.** Skip any optimization that might compromise accuracy, slow down useful work or hide relevant context. The skill leaves the model, reasoning effort, service tier, independent review, tests and network settings alone.

## When to skip extra processing

Use the original for small files, a first reading, uncertain benefits or time-sensitive work. Pick one appropriate helper when useful. A single edit to a story can change a character’s motivation, so read the relevant scenes in full. Check callers, dependencies and tests during code review. For tables, check all relevant rows locally and surface counts and exceptions. Use page text for structure and actual visual checks for layout.

## Install

Download the repository and copy the [traffic-saver directory](skills/traffic-saver) with all its contents to **one** of these locations. Check for an existing installation before copying.

- Project only — `.agents/skills/traffic-saver/` under the project root
- Windows user — `%USERPROFILE%\.agents\skills\traffic-saver\`
- macOS or Linux user — `~/.agents/skills/traffic-saver/`

Alternatively, ask Codex to install the skill.

> Install skills/traffic-saver from ssyynn9696/codex-media-preview on GitHub in my user skills directory after reviewing the files. Keep other settings unchanged.

### Optional default for matching tasks

Codex can [select a matching skill](https://learn.chatgpt.com/docs/build-skills) automatically. You can also invoke `$traffic-saver` explicitly. To make the preference part of new sessions, ask Codex once after installation.

> Preserve my existing user-level AGENTS.md and add or merge this preference. Use $traffic-saver by default for visual batches, video review, repeated screenshot checks, repetitive logs and multi-round revision comparisons. Skip small jobs. If the baseline is uncertain or context has changed, reread the relevant source, dependencies and constraints first. Preserve reasoning effort, speed, verification and necessary context. Do not clear history or modify memory to save bandwidth.

[User instructions](https://learn.chatgpt.com/docs/agent-configuration/agents-md) guide the agent. They cannot enforce invocation on every task or intercept requests. Installation alone does not edit those preferences. Remove the added preference to opt out.

### Requirements

The text and measurement helpers use Python 3.10+ and its standard library. Image previews need Pillow 10.1+ in the same environment. Run `python -m pip install "Pillow>=10.1"` if needed. Video sampling also requires the ffmpeg and ffprobe executables on PATH. The skill can use other local tools or inspect originals directly if dependencies are unavailable.

## Try it

> $traffic-saver Compare before.png and after.png. Confirm which order changed and read the new label at native size. Flag anything that needs testing in a running browser.

> $traffic-saver Review the storyboard for character consistency. Use a numbered overview for navigation. Inspect original frames for details and watch continuous footage to check the transitions.

> $traffic-saver Investigate build.log. Look for warnings, failures and the root cause. Check the relevant source and full stack trace before proposing a fix.

For local review, supply accessible paths when appropriate. Files already attached to a conversation may have been transmitted. For long projects, use paths, timestamps and verified findings for handoffs. Give reviewers full sources and context whenever needed. Plain writing tasks rarely benefit from this preprocessing.

## CLI reference

From `skills/traffic-saver/` run the following with your own paths and a private scratch directory.

~~~sh
python scripts/measure.py A.png B.png C.png
python scripts/preview.py images A.png B.png C.png --edge 1024 --out .traffic-review
python scripts/preview.py diff before.png after.png --pad 96 --out .traffic-review
python scripts/preview.py crop A.png --box 20 30 480 120 --out .traffic-review
python scripts/preview.py video clip.mp4 --frames 6 --out .traffic-review
python scripts/excerpt.py build.log --match error --match warn --match fail --context 3 --max-bytes 8192
python scripts/measure.py A.png B.png --compare .traffic-review/REPLACE_WITH_PREVIEW.jpg
~~~

| Tool | Output and limits |
| --- | --- |
| measure | SHA-256 duplicates by 1-based position. A negative difference means the review files are larger. |
| images | A single JPEG or numbered sheet on gray. Up to 12 files, with exact duplicate bytes skipped. The overview edge accepts 256 to 2048 px. Small images stay small. Use another viewer for images over 40 MP, animated images and high-bit-depth PNGs. |
| diff | Two native-size PNG crops around changed pixels. Increase padding if the surrounding labels are missing. The full change box uses exclusive right and bottom coordinates. An empty box confirms equal decoded 8-bit RGBA pixels only. Verify color management, accessibility and interactions independently. |
| crop | X, Y, width and height in EXIF-oriented pixels. Review PNGs omit profiles and metadata. Use originals for color-critical review. |
| video | Local MP4, MOV, MKV or WebM with 1 to 12 visual samples. Times are requested interval midpoints. Check original motion, brief defects and audio separately. Maximum input pixel count is 8192 × 4320. Each subprocess has a 15-second timeout. |
| excerpt | Numbered UTF-8 text. Default head and tail are 12 and 20 lines. Repeated literal matches use case-insensitive OR with two lines of context by default. Output defaults to 8192 bytes and each line gets up to a quarter. Dots mark omissions. The clipped count covers shortened lines shown. Expand the review when needed. Search terms can miss domain-specific or translated warnings. |

### Optional exact comparisons

~~~sh
python scripts/lossless.py screen.png --out .traffic-review
python scripts/preview.py diff before.png after.png --regions --out .traffic-review
python scripts/changes.py before.txt after.txt --context 3
python scripts/repeats.py build.log
~~~

- **Full-size review.** For plain static 8-bit PNGs between 32 KiB and 64 MiB, up to 16 million pixels, verify every decoded RGBA pixel after lossless WebP encoding. Skip if the viewer lacks support, the copy would save less than 10%, or the input carries color profiles or orientation data. Review copies omit metadata. Honor `use_original` and check originals for color, edits and delivery.
- **Distant screenshot changes.** Review every before/after pair. The helper checks all pixels, pads by 96 pixels and splits into at most six regions only if their combined area is at most half the single crop area. Expand context when needed. If `prefer_originals` is true, the source files are no larger.
- **Revisions.** Compare two stable UTF-8 snapshots up to 2 MiB and 100,000 lines each. Use only with a previously reviewed baseline. Quoted hunks preserve whitespace and line endings. Exit 1 means use originals. Exit 2 indicates unavailable files or invalid arguments. These hunks are for review, not for Git patch application.
- **Repeated logs.** Only identical adjacent UTF-8 lines are folded. When `complete` is true, expand each `[count, line]` in order to restore every byte. Add `--numbered` for `[first line, count, line]` with 1-based positions. When incomplete, inspect the source. Both text helpers default to 8192 output bytes, adjustable with `--max-bytes`. The separate excerpt tool reports `omitted_hits` when the output budget hides matching lines.

## Reproducible example

Run from the repository root with synthetic inputs.

~~~sh
python examples/demo.py
python -B -m unittest discover -s tests -v
~~~

A Python 3.13 and Pillow 12.3 run measured 77,857 bytes for two 2400 × 1440 screenshots with a single added dot. The pair of native-size crops used 3,022 bytes. A 260,026-byte sample log yielded 126 bytes around the only error. Output sizes vary by encoder. A widespread UI change can make crops as large as the originals.

These are **local file and text sizes**. The scripts cannot measure uploads, change how a client sends history or determine provider charges. To compare real usage, hold the model, reasoning level and network conditions steady on similar tasks. Verify work quality, missed defects and time first, then compare the same network or provider counters. Allow for background activity and delayed accounting.

### Replay checks

Run `python examples/quality_check.py` to verify reconstruction and measure elapsed time including process startup. One synthetic run produced the following local byte counts.

| Sample | Baseline bytes | Review bytes | Check |
| --- | ---: | ---: | --- |
| Two distant changes in a 2400 × 1440 UI | One before/after region pair, 110,410 | Separate pairs, 9,960 | Reconstructed every pixel |
| Full screenshot | PNG 55,899 | WebP 8,374 | Verified every decoded RGBA channel |
| 20,000 repeated lines with a warning and a final message | 140,021 | 102 | Restored every byte |
| Two edits in 4,000 lines | New version 100,002 | 601 | Replayed the changes on the known baseline byte for byte |

Treat these as separate examples. Pixel or byte equality cannot guarantee identical reasoning outcomes or zero processing cost. Performance depends on the task and machine.

### When the savings disappear

The high-repetition example repeats one line 20,000 times. The revision example changes only two of 4,000 lines. The comparison excludes the initial baseline, follow-up reads and transport overhead.

Run `python examples/limits.py` for counterexamples. A log with 200 unique lines falls back. Pairs of identical lines reduce 3,400 bytes to 2,527 bytes, about 26%. Changing timestamps prevent exact matches.

Two settings files both change a timeout from 30 to 60. The change excerpts are identical, but one unit is seconds and the other is milliseconds. Read the actual unit declarations before judging impact. A byte-reversible representation can still omit context the model needs. Reopen relevant sources if prior context is unavailable. The scripts do not manage chat history or persistent memory.

## Privacy and removal

The helpers process explicitly selected local files. They make no network requests, collect no telemetry and never inspect account credentials, chat history or proxy settings on their own. Cloud placeholders can cause the operating system to fetch files. Material shown to a model may still travel over the network. Treat crops, logs and excerpts as private. Keep scratch directories out of version control.

To uninstall, remove the installed traffic-saver directory and any unneeded preview copies. An independent community project.
