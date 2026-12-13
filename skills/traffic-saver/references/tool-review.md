# Repeated tool checks

Apply only the relevant section. Follow the host's tool policies, permissions and required setup. Never disable tools, validation, monitoring, logging or parallel work to save bytes. Keep normal one-off calls simple.

## Blender

- For live work use the connected Blender tool's required initialization. If supported, scope scene queries by object, hierarchy and fields. Ask for position, dimensions, counts or topology directly. Keep the current frame, units, evaluation mode and coordinate space explicit.
- When a trusted Blender Python session already exists and native tools lack the needed fields, the bundled `scripts/blender_facts.py` exposes `facts(bpy.context, ["Object"])`. An empty list gives counts and render settings. Pass exact names, up to 12 per call. Check status for missing, hidden or ambiguous objects and non-object modes. Hidden objects can have stale evaluated values. Never run scripts embedded in scene data to obtain a summary.
- This reports current view-layer objects, world origins and Blender dimensions in Blender units. Base and viewport-evaluated mesh counts can differ. Render dimensions are X, Y and percentage. An assigned camera or a visibility flag alone cannot establish what renders. Check linked assets, caches, instances, drivers, modifiers, shape keys and final render state as the question requires. A file on disk may differ from unsaved work.
- For visual work keep the necessary angles, lighting, material checks, close-ups and motion. Compare renders at matching camera, frame, resolution and settings. Use original references when making decisions. Never reduce render samples, texture quality or delivery resolution to save traffic.

## Computer Use

- For state or text, use supported structured reads when adequate. For appearance, interaction and uncertain state, inspect the actual interface. Follow required screenshots, visibility checks and confirmations.
- Use fresh evidence after actions, loading, resize, focus or selection changes. Reuse an existing screenshot only if the relevant state is still known. Wait for meaningful completion signals rather than taking a series of identical screenshots. Never infer success from an unchanged image.
- Prefer a supported window/region capture only when context, overlays and neighboring controls remain clear. A crop made after an image already entered the conversation cannot undo that transfer.

## CLI and MCP

- Use the existing authorized session where possible. Avoid duplicate discovery, installation, startup or retries. Preserve required initialization and clean environments for reproducibility. Never replay a side-effecting command to reduce its output.
- Ask for relevant fields or a scoped operation at source when supported. Check continuation tokens, truncation, warnings and partial responses. Retrieve all needed pages and include dependencies and exceptions. Do not reuse cached findings across changes in versions, arguments, environment, permissions or state.
- For large local outputs, use native logging or private files when this preserves behavior. Keep stdout, stderr and the original exit status. Check the full relevant data locally, then return evidence such as counts, exceptions and exact locations. Avoid interactive redirection when it changes behavior. Do not paste binary blobs, scene dumps or inline image strings when a trusted, accessible file reference works.
- A remote service cannot necessarily read a local path. Never publish a file to make it accessible. If a tool requires the original input, use its authorized transfer method. This skill cannot intercept automatic attachments, protocol traffic, remote tool startup or client history.
