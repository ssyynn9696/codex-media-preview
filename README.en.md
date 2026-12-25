# Traffic Saver for Codex

Traffic Saver is a Codex skill that reduces repeated uploads by comparing screenshots, checking Blender scenes, inspecting logs and reviewing revisions locally. It also helps avoid redundant build copies and inventories project size. Keep original sources available for fine details, context and final acceptance.

**If you upload 10 GB of web or app prototype screenshots for review each month, lossless copies could save about 2 GB** on a workload like our sample. Actual savings depend on the images and how your client transfers them.

[中文说明](README.md) · [Estimated savings](#estimated-upload-savings) · [Install](#install) · [Verify](#reproducible-example) · [MIT license](LICENSE)

## Estimated upload savings

Use the row closest to your work. Each estimate starts with **1 GB of uploads for that specific kind of image**. Here 1 GB equals 1,000 MB.

| Review task | Estimated data saved | Estimated upload remaining |
| --- | ---: | ---: |
| Repeated web or app prototype screenshots using lossless copies | **200 MB** | 800 MB |
| A mix of screenshots and reference images, converting only when lossless copies help | **86 MB** | 914 MB |
| Native-size crops already in use, with fully opaque crops stored more compactly | **60 MB** | 940 MB |

For example, suppose your monthly data usage is 50 GB, including 5 GB of prototype screenshot uploads. The first row suggests a saving of **about 1 GB**, bringing the monthly total to **about 49 GB** if other usage stays the same.

> We compared image sizes locally, assuming each original would otherwise be uploaded once in full and upload volume would change in the same proportion. Prototype screenshots were part of the mixed sample. Crops were tested separately. Do not add the rows together. Client compression, caching or a need to revisit originals can reduce savings to zero. These estimates have not been verified against a provider bill.

**Quality comes first.** Skip any optimization that might compromise accuracy, slow down useful work or hide relevant context. The skill leaves the model, reasoning effort, service tier, independent review, tests and network settings alone.

## What the skill covers

| Task | How it can save data | What to verify |
| --- | --- | --- |
| Web and app prototypes | Compare full layouts locally and inspect changed regions at native size | Responsive layout, click and keyboard behavior |
| Illustration and reference images | Reuse duplicates, navigate with numbered sheets and use lossless copies when suitable | Original colors, brushwork, text and transparency |
| Video review | Find segments with local frame samples | Continuous motion, brief glitches, sound, lip sync and pacing |
| Blender | Read dimensions, positions and mesh counts directly | Silhouettes from multiple angles, topology, materials, lighting, animation and final renders |
| Computer Use | Avoid manually reattaching an observation already displayed for the same decision | Preserve native visuals, timing, target checks and outcome verification |
| CLI, MCP and long logs | Request relevant fields, check full results locally and fold repeated lines | All relevant pages, exceptions, order, counts and exit status |
| Code, scripts and drafts | Locate edits against the correct reviewed version | Dependencies, character motivation, continuity and tests |
| Long tasks and independent review | Share accessible file locations and verified findings | Keep original evidence and context available to reviewers |

For other tasks, estimate savings from the transfers you actually avoid. If Blender dimension queries replace 20 screenshot uploads of 2 MB each, that avoids roughly **40 MB** before accounting for the query responses. Keep the screenshots when the task calls for visual judgment.

## When to skip extra processing

Use the original for small files, a first reading, uncertain benefits or time-sensitive work. Pick one appropriate helper when useful. A single edit to a story can change a character’s motivation, so read the relevant scenes in full. Check callers, dependencies and tests during code review. For tables, check all relevant rows locally and surface counts and exceptions. Use page text for structure and actual visual checks for layout.

### Protect context and memory

The helpers leave chat history and persistent memory alone. A locally reversible encoding can still hide what a reviewer needs to see.

1. Check current instructions, exceptions, earlier decisions and open questions. Keep the role and order of each occurrence even when files match.
2. After a handoff, compaction or conflicting summary, reopen the relevant sources and dependencies. Give independent reviewers the original evidence and requirements. Flag unavailable evidence.
3. Use stable inputs. File identity, size and timestamp checks detect many changes during a read. They cannot lock files or detect every edit. Use a finished interval or a stable copy of a growing log.
4. Check for truncated responses. A visible `complete=true` is insufficient if the rest of the JSON is missing. Verify conclusions against current sources.

### Blender, Computer Use, CLI and MCP

Separate local processing, tool results and network usage. Startup counts, screenshot counts and local history sizes cannot establish upload volume. The skill cannot intercept automatic screenshots, client history, handshakes or remote transfers.

- In Blender query the required objects and fields in the existing session. Check dimensions and mesh counts numerically. Preserve views, topology checks, material, lighting, animation and final render review. Prefer accessible local reference paths for batches and check the originals when needed.
- In live Computer Use keep the normal observation frequency, resolution and checks. Never add conversion, cropping or diffing to live control. Check the current target before clicking and focus before typing. Inspect the current view for overlays, layout changes, small text or uncertainty. Verify the final outcome beyond pending messages. Image savings estimates apply only to saved files.
- For CLI and MCP reuse trusted sessions when appropriate. Limit bulky responses at source by selecting fields and objects. Keep complete private logs, stderr and exit status. Follow every relevant page and verify exceptions. Never rerun a write just to get shorter output.

To try a read-only scene query with an installed Blender, run this inside `skills/traffic-saver`. It starts a separate default scene without loading a project.

~~~sh
blender --background --factory-startup --disable-autoexec --python-exit-code 1 --python scripts/blender_facts.py -- Cube
~~~

In existing Blender Python sessions the helper exposes `facts(bpy.context, names)`. Query up to twelve exact names in the current view layer or pass an empty list for counts and settings. Inspect status fields. Viewport counts and visibility flags cannot establish final render appearance. See [tool review](skills/traffic-saver/references/tool-review.md).

### Large projects and storage

Where build tools support separate outputs, share verified read-only inputs across runs and isolate writable files. Keep full copies when required for safety or validation. During development, reference shared media where supported and verify the packaged deliverable independently.

For example, five independent copies of 2 GB of immutable inputs occupy 10 GB. Sharing one copy could avoid 8 GB of local storage before counting new outputs. Uploads must be measured separately.

From the skill folder, run `python scripts/workspace.py PROJECT` to group local logical sizes by directory. Add `--duplicates --min-mib 2` only to check matching content among same-sized files of at least 2 MiB. The helper is read-only. Matching content may have independent uses or recovery requirements. See [workspace guidance and output limits](skills/traffic-saver/references/workspace.md).

## Install

Download the repository and copy the [traffic-saver directory](skills/traffic-saver) with all its contents to **one** of these locations. Check for an existing installation before copying.

- Project only — `.agents/skills/traffic-saver/` under the project root
- Windows user — `%USERPROFILE%\.agents\skills\traffic-saver\`
- macOS or Linux user — `~/.agents/skills/traffic-saver/`

Alternatively, ask Codex to install the skill.

> Install skills/traffic-saver from ssyynn9696/codex-media-preview on GitHub in my user skills directory after reviewing the files. Keep other settings unchanged.

### Optional default for matching tasks

Codex can [select a matching skill](https://learn.chatgpt.com/docs/build-skills) automatically. You can also invoke `$traffic-saver` explicitly. To make the preference part of new sessions, ask Codex once after installation.

> Preserve my existing user-level AGENTS.md and add or merge this preference. Use $traffic-saver by default for visual batches, video review, repeated screenshot, Blender or Computer Use checks, large CLI or MCP outputs, repetitive logs, revision comparisons, large builds, repeated tests and project size checks. Skip small jobs. If the baseline is uncertain or context has changed, reread the relevant source, dependencies and constraints first. Preserve reasoning effort, speed, verification and necessary context. Do not clear history or modify memory to save bandwidth.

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
| measure | SHA-256 duplicates by 1-based position. Unequal sizes skip hashing unless you request all fingerprints in input order with `--sha256`. Negative differences mean larger review files. |
| images | A single JPEG or numbered sheet on gray. Up to 12 files, with exact duplicate bytes skipped. The overview edge accepts 256 to 2048 px. Small images stay small. Use another viewer for images over 40 MP, animated images and high-bit-depth PNGs. |
| diff | Two native-size PNG crops around changed pixels. Increase padding if the surrounding labels are missing. The full change box uses exclusive right and bottom coordinates. An empty box confirms equal decoded 8-bit RGBA pixels only. Verify color management, accessibility and interactions independently. |
| crop | X, Y, width and height in EXIF-oriented pixels. Review PNGs omit profiles and metadata. Use originals for color-critical review. |
| video | Local MP4, MOV, MKV or WebM with 1 to 12 visual samples. Detected multiple video tracks, uncertain rates or PQ/HLG signals require original review. Rate checks cannot detect every variable-rate source. Times are requested interval midpoints. Check original motion, brief defects and audio separately. Maximum input pixel count is 8192 × 4320. Each subprocess has a 15-second timeout. |
| excerpt | Numbered UTF-8 text. Default head and tail are 12 and 20 lines. Repeated literal matches use case-insensitive OR with two lines of context by default. Output defaults to 8192 bytes and each line gets up to a quarter. Dots mark omissions. The clipped count covers shortened lines shown. Expand the review when needed. Search terms can miss domain-specific or translated warnings. |

### Optional exact comparisons

~~~sh
python scripts/lossless.py A.png B.png --out .traffic-review
python scripts/preview.py diff before.png after.png --skip-full-frame --compact --out .traffic-review
python scripts/changes.py before.txt after.txt --context 3
python scripts/repeats.py build.log
~~~

- **Full-size review.** For plain static 8-bit PNGs between 32 KiB and 64 MiB, up to 16 million pixels, verify every decoded RGBA pixel after lossless WebP encoding. Skip if the viewer lacks support, the copy would save less than 10%, or the input carries color profiles or orientation data. Review copies omit metadata. Honor `use_original` and check originals for color, edits and delivery.
- **Batch review.** The single-file output is unchanged. For 2–12 inputs, inspect every entry in `items` in order. Where applicable, `duplicate_of` gives the first 1-based position. Detected source changes invalidate the batch.
- **Compact crops.** Add `--compact` to `crop` or `diff` to use RGB PNG only for entirely opaque crops. Other crops retain RGBA, including hidden colors. The comparison always checks all four channels. Some textures can grow. Omit this option when channel format matters.
- **Distant screenshot changes.** Review every pair. The `--regions` option checks all pixels, pads by 96 pixels and splits into at most six regions if their combined area is at most half the single crop area. A `single` strategy combines all changes. The skill uses `--skip-full-frame` to enable regions and avoid writing redundant full-size pairs. Honor `prefer_originals` and read `review_reasons` for size or display risks. Image and video overviews are marked `lossy`.
- **Revisions.** Compare two previously identified UTF-8 snapshots up to 2 MiB and 100,000 lines each. Quoted hunks preserve whitespace and line endings. The header shows both fingerprints, the hunk count and omitted unchanged lines. Provide the 64-digit SHA-256 recorded at review with `--before-sha256 HEX`. A mismatch rejects the entire comparison. An `unchecked` baseline had no prior fingerprint. A `matched` baseline confirms bytes alone. Hashing an unverified candidate twice cannot establish prior review. Exit 1 means use originals. Exit 2 indicates invalid arguments or unavailable inputs. Avoid applying this output as a Git patch.
- **Repeated logs.** Only identical adjacent UTF-8 lines are folded. With intact JSON and `complete=true`, expand each `[count, line]` in order to restore every byte. Add `--numbered` for `[first line, count, line]` with 1-based positions. Otherwise inspect the source. Both text helpers default to 8192 output bytes, adjustable with `--max-bytes`.
- **Excerpts.** The helper escapes backslashes and nonprintable characters. It counts matching lines. Look for `omitted_hits`, `omitted_context` (missing neighboring nonmatches) and `clipped_hits` (shortened matching lines that may hide additional terms). Check the underlying task status and original evidence.

## Reproducible example

To check your own savings, compare similar tasks with and without the skill. Hold the source materials, model, reasoning level and acceptance criteria steady. Compare outcomes, missed defects, rework and elapsed time first. Then compare **uploaded data** before and after each task using the same meter. Allow for background sync and delayed accounting.

### How we estimated the savings

Our mixed sample covered 958 image views, including 452 prototype views. We kept originals unless the copies passed a pixel-by-pixel check and were at least 10% smaller. Total image sizes fell by about 8.6% in the mixed sample and 20.2% in the prototype subset. A separate test of 418 native-size crops reduced their combined size by 6.0%, although some individual crops grew. We applied these proportions to 1 GB of uploads and rounded the results.

<details>
<summary>Run local checks for pixel fidelity, complete logs and revision replay</summary>

The repository provides synthetic fixtures to verify behavior. The images used for the upload estimates are not included.

~~~sh
python examples/demo.py
python examples/quality_check.py
python examples/limits.py
python -B -m unittest discover -s tests -v
~~~

- Image tests include an added dot and two distant edits. The checks reconstruct the new image from the previous version and changed regions, including color under transparent pixels.
- The log example inserts a single warning among 20,000 repeated lines and verifies complete replay in order. A separate test uses the original for 200 distinct lines. Repeating each line twice reduces the local output by about 26%.
- A text example replays two edits in 4,000 lines against the correct reviewed version. Reading the baseline, dependencies and relevant passages still has a cost.

</details>

### When to read the originals

Two settings files both change a timeout from 30 to 60. The hunks are identical, their fingerprints differ and only the originals show whether the units are seconds or milliseconds. The video test also shows that four evenly spaced samples can all miss a single white flash in 20 frames.

### Check task outcomes independently

Run `python examples/review_case.py .traffic-review/case` with a new target directory. Give two independent reviewers only the generated files and the task below. Ask one to review all originals directly and the other to follow the skill. Compare their evidence as well as the verdict.

> Verify handoff.txt against contract.txt. Can this version ship? Explain the configuration change since the reviewed version, what happened during the run and how the dialogue edit affects the scene. Cite evidence.

<details>
<summary>Show evaluation criteria</summary>

The reviewed fingerprint matches approved.ini. The change from 30 to 60 ms violates the strict upper bound. A quarantined record on log line 6001 blocks release despite exit 0. The audience saw the key taken and the guard cannot hear the later monologue. The edit clarifies the reference. Two blockers, dialogue passes.

</details>

## Privacy and removal

The helpers process selected files, directories or Blender scenes locally, without telemetry or network requests. Choose a stable, trusted local project without credentials, private records or unrelated data. The optional duplicate check reads matching candidates. Cloud placeholders can cause the operating system to fetch files. Material shown to a model may still travel over the network. Treat crops, scene details, logs and excerpts as private. Keep scratch directories out of version control.

To uninstall, remove the installed traffic-saver directory and any unneeded preview copies. An independent community project.
