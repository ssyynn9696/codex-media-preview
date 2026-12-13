"""Read selected evaluated object facts in Blender without rendering or saving."""
from collections import Counter
import json
import sys

MAX_OBJECTS = 12


def facts(context, names):
    """Inspect named objects at the current frame in the current view layer."""
    if len(names) > MAX_OBJECTS:
        raise ValueError(f"Choose at most {MAX_OBJECTS} exact names per query.")
    scene = context.scene
    objects = context.view_layer.objects
    summary = {
        "scope": "current view layer, current frame, original objects only",
        "frame": scene.frame_current,
        "subframe": scene.frame_subframe,
        "unit_system": scene.unit_settings.system,
        "scale_length": scene.unit_settings.scale_length,
        "distance": "Blender units",
        "counts": dict(Counter(obj.type for obj in objects)),
        "camera_assigned": scene.camera is not None,
        "render": [scene.render.resolution_x, scene.render.resolution_y, scene.render.resolution_percentage],
        "objects": [],
        "limits": "Viewport evaluation only. No render, instance expansion, mesh health or appearance verdict.",
    }
    if not names:
        return summary
    wanted = {name: [] for name in names}
    for obj in objects:
        if obj.name in wanted:
            wanted[obj.name].append(obj)
    graph = context.evaluated_depsgraph_get()
    for name in names:
        row = {"name": name}
        summary["objects"].append(row)
        matches = wanted[name]
        if len(matches) != 1:
            row["status"] = "ambiguous" if matches else "missing_in_view_layer"
            continue
        obj = matches[0]
        if obj.mode != "OBJECT":
            row["status"] = "inspect_active_mode"
            continue
        # Blender may keep stale transforms or unevaluated geometry for
        # hidden objects. Never change visibility to force an update.
        if not obj.visible_get(view_layer=context.view_layer):
            row.update(status="inspect_hidden_object", type=obj.type, visible_in_view_layer=False)
            continue
        current = obj.evaluated_get(graph)
        row.update(
            status="observed",
            type=obj.type,
            world_origin=list(current.matrix_world.translation),
            dimensions=list(current.dimensions),
            visible_in_view_layer=True,
            hide_render_flag=bool(current.hide_render),
            modifiers=[m.type for m in obj.modifiers],
        )
        if obj.type == "MESH":
            for key, mesh in (("base_mesh", obj.data), ("evaluated_mesh", current.data)):
                row[key] = {"vertices": len(mesh.vertices), "edges": len(mesh.edges),
                            "faces": len(mesh.polygons), "material_slots": len(mesh.materials)}
    return summary


def main():
    import bpy
    names = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    result = facts(bpy.context, names)
    print("TRAFFIC_SAVER_FACTS " + json.dumps(result, separators=(",", ":"), allow_nan=False))


if __name__ == "__main__":
    main()
