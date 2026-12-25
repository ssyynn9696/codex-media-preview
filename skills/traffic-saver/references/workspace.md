# Large builds, test runs and media projects

Use this only for a task likely to make substantial copies or when the user asks about project size. Leave existing projects, client settings, sync rules and retention policies alone unless the task calls for changes.

## Prevent avoidable copies

- Check how the build opens inputs, resolves relative paths, writes caches and restores a failed run. Keep a versioned, immutable source and give each concurrent job its own writable staging area on the intended local volume. Prefer existing incremental build support. Reuse immutable inputs only when the consumer cannot modify them and the input version, toolchain, options and dependencies match. Never hard-link mutable files. Keep full isolated copies for in-place tools or uncertain rebuilds. Preserve clean builds and independent tests.
- Put project intermediates in an explicit, private working directory separate from outputs and recovery files. Check the process's actual temporary location before a large job. If supported, scope scratch paths to this job alone. Do not redirect global temporary folders or move a user's files. Keep track of generated paths, source version, owner, rebuild instructions and rollback references when many runs accumulate.
- During development let pages share versioned local images/audio when the target format permits. Package the requested standalone version with all assets and verify offline behavior, visual detail, audio and interactivity. Preserve Blender external dependencies and packed assets. Reuse a preview only for an identical source and view state. Open original media whenever needed.
- For large projects, use existing build metadata first. At a useful milestone, summarize substantial new work directories separately from deliverables and recovery data. Only report growth with comparable before/after measurements. Avoid repeated full scans on the critical path.

## Optional read-only inventory

Run from this skill directory on one stable, trusted local project or a smaller work folder. Never scan a drive, home, shared mount, live sync root, credentials or conversation history. Use a known local subfolder if the tree mixes private or unrelated data. File names in the output may be sensitive.

```sh
python scripts/workspace.py PROJECT --limit 10
python scripts/workspace.py PROJECT --duplicates --min-mib 2 --limit 10
```

The default walks metadata. The second command also reads equal-size candidate files of at least 2 MiB, which can cost significant disk I/O. Use it only if content equality matters. The scope limit applies to reported entries, not scanning time. The helper skips links, Windows reparse points, recognizable offline files, other devices and special files. It cannot detect all remote mounts, concurrent changes or every cloud placeholder.

- `logical_bytes` counts a file identity once and attributes hard links to the first path. `top` groups by immediate child. The dot groups files directly under the root. Review `hardlink_aliases`, `skipped`, `omitted_top`, `duplicates.omitted_groups` and the threshold. An alias-only entry can have zero counted bytes and still contain needed files. Each group shows at most three example paths and counts the others in `omitted_paths`. Verify all paths separately before considering a change. A complete scan can still have a shortened display.
- Missing or invalid output, `complete=false` or unstable data means incomplete evidence. State the gaps. Never treat missing items as absent. This is a best-effort inventory. Files may change during the scan.
- A matching digest identifies matching file contents only. Check scripts, references, running tasks, unique data, alternate streams, permissions, rollback and failed cases. Never infer safe removal, freeable disk space, network traffic or client billing from these totals.

## Finish safely

Retain the only copy, source, deliverables, dependencies, failure evidence, logs needed to reproduce results and rollback material. Never classify a whole folder by name, age, missing manifest or a few duplicate files. Identify only verified, reproducible scratch candidates. If unsure, keep them. The helper has no cleanup mode. Require explicit authorization for the actual paths before removing existing data. Check current state and ownership again immediately before any separately authorized cleanup. Keep the original work and backups intact.

For a bandwidth diagnosis, compare upload counters at the start and end of normal build, review and packaging phases where available. Note other transfers and changes in workload. Never change proxy, DNS, speed tier or context to collect a comparison.
