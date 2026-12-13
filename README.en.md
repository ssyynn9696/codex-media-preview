# Traffic Saver for Codex

[中文说明](README.md) · [Skill](skills/traffic-saver) · [MIT license](LICENSE)

Review visual changes and long logs using small local inputs when they contain enough evidence. Keep originals for verification. A changed label might need only a small crop. A typography review, timing check or color decision may require the entire source.

**Quality comes first.** Skip any optimization that might compromise accuracy, slow down useful work or hide relevant context. The skill leaves the model, reasoning effort, service tier, independent review, tests and network settings alone.

## Install

Download the repository and copy the [traffic-saver directory](skills/traffic-saver) with all its contents to **one** of these locations. Check for an existing installation before copying.

- Project only — `.agents/skills/traffic-saver/` under the project root
- Windows user — `%USERPROFILE%\.agents\skills\traffic-saver\`
- macOS or Linux user — `~/.agents/skills/traffic-saver/`

Alternatively, ask Codex to install the skill.

> Install skills/traffic-saver from ssyynn9696/codex-media-preview on GitHub in my user skills directory after reviewing the files. Keep other settings unchanged.

Open a new chat and invoke `$traffic-saver`. Restart Codex if it does not appear. See the [official guide to skills](https://developers.openai.com/codex/skills/).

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

## Reproducible example

Run from the repository root with synthetic inputs.

~~~sh
python examples/demo.py
python -B -m unittest discover -s tests -v
~~~

A Python 3.13 and Pillow 12.3 run measured 77,857 bytes for two 2400 × 1440 screenshots with a single added dot. The pair of native-size crops used 3,022 bytes. A 260,026-byte sample log yielded 126 bytes around the only error. Output sizes vary by encoder. A widespread UI change can make crops as large as the originals.

These are **local file and text sizes**. The scripts cannot measure uploads, change how a client sends history or determine provider charges. To compare real usage, hold the model, reasoning level and network conditions steady on similar tasks. Verify work quality, missed defects and time first, then compare the same network or provider counters. Allow for background activity and delayed accounting.

## Privacy and removal

The helpers process explicitly selected local files. They make no network requests, collect no telemetry and never inspect account credentials, chat history or proxy settings on their own. Cloud placeholders can cause the operating system to fetch files. Material shown to a model may still travel over the network. Treat crops, logs and excerpts as private. Keep scratch directories out of version control.

To uninstall, remove the installed traffic-saver directory and any unneeded preview copies. An independent community project.
