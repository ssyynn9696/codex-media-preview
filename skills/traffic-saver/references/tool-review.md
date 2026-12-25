# Repeated tool checks

Apply only the relevant section. Follow the host's tool policies, permissions and required setup. Never disable tools, validation, monitoring, logging or parallel work to save bytes. Keep normal one-off calls simple.

## Blender

- For live work use the connected Blender tool's required initialization. If supported, scope scene queries by object, hierarchy and fields. Ask for position, dimensions, counts or topology directly. Keep the current frame, units, evaluation mode and coordinate space explicit.
- When a trusted Blender Python session already exists and native tools lack the needed fields, the bundled `scripts/blender_facts.py` exposes `facts(bpy.context, ["Object"])`. An empty list gives counts and render settings. Pass exact names, up to 12 per call. Check status for missing, hidden or ambiguous objects and non-object modes. Hidden objects can have stale evaluated values. Never run scripts embedded in scene data to obtain a summary.
- This reports current view-layer objects, world origins and Blender dimensions in Blender units. Base and viewport-evaluated mesh counts can differ. Render dimensions are X, Y and percentage. An assigned camera or a visibility flag alone cannot establish what renders. Check linked assets, caches, instances, drivers, modifiers, shape keys and final render state as the question requires. A file on disk may differ from unsaved work.
- For visual work keep the necessary angles, lighting, material checks, close-ups and motion. Compare renders at matching camera, frame, resolution and settings. Use original references when making decisions. Never reduce render samples, texture quality or delivery resolution to save traffic.

## Computer Use

- Keep the native tool workflow and required checks. A fresh structured read can answer a plain state or text question when sufficient. For layout, tiny text, canvas controls, overlays, motion, drag targets or conflicts, use current native visual evidence with full relevant context. Preserve host confirmations and normal observation frequency.
- Ground actions in the latest valid observation for the correct window, tab and target. Refresh as required after input, loading, scrolling, focus, selection, zoom, resize, reflow, unexpected events or a handoff. Verify focus before typing. Use the host's current coordinate system. Old views are for historical comparisons only.
- A pending message, static screen or changed pixels alone cannot establish success. Check the task's completion signal and error state. If the result is uncertain, inspect it before any retry. Never replay a consequential action to obtain a cleaner result.
- If the tool already displayed an observation for this decision, omit only a redundant manual re-attachment. Do not suppress automatic screenshots or a new check. Never insert conversion, hashing, crops, diffs, frame caps, timers or extra tool calls into live control for savings. Saved screenshots can be reviewed separately with the file helpers.

## CLI and MCP

- Use the existing authorized session where possible. Avoid duplicate discovery, installation, startup or retries. Preserve required initialization and clean environments for reproducibility. Never replay a side-effecting command to reduce its output.
- For repeated authorized requests to the same origin in scripts you control, reuse a client connection pool when supported. Isolate users, credentials and jobs. Keep certificate checks, network policy, concurrency, timeouts and fresh-result requirements intact. Do not replay writes, change exit routes or adjust DNS for savings.
- Ask for relevant fields or a scoped operation at source when supported. Check continuation tokens, truncation, warnings and partial responses. Retrieve all needed pages and include dependencies and exceptions. Do not reuse cached findings across changes in versions, arguments, environment, permissions or state.
- For large local outputs, use native logging or private files when this preserves behavior. Keep stdout, stderr and the original exit status. Check the full relevant data locally, then return evidence such as counts, exceptions and exact locations. Avoid interactive redirection when it changes behavior. Do not paste binary blobs, scene dumps or inline image strings when a trusted, accessible file reference works.
- A remote service cannot necessarily read a local path. Never publish a file to make it accessible. If a tool requires the original input, use its authorized transfer method. This skill cannot intercept automatic attachments, protocol traffic, remote tool startup or client history.
