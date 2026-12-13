"""Exercise read-only inspection in a separate, factory-default Blender instance."""
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import unittest
from types import SimpleNamespace

SCRIPT = Path(__file__).resolve().parents[1] / "skills" / "traffic-saver" / "scripts" / "blender_facts.py"
sys.path.insert(0, str(SCRIPT.parent))
import blender_facts
sys.path.pop(0)

BLENDER = os.getenv("BLENDER_BIN") or shutil.which("blender")


class Limits(unittest.TestCase):
    def test_no_silent_truncation(self):
        with self.assertRaises(ValueError):
            blender_facts.facts(None, ["Object"] * 13)

    def test_ambiguous_linked_names_and_edit_mode(self):
        scene = SimpleNamespace(frame_current=1, frame_subframe=0,
            camera=None, unit_settings=SimpleNamespace(system="NONE", scale_length=1),
            render=SimpleNamespace(resolution_x=32, resolution_y=32, resolution_percentage=50))
        objects = [SimpleNamespace(name=n, mode="EDIT", type="MESH") for n in ("A", "A", "B")]
        context = SimpleNamespace(scene=scene, view_layer=SimpleNamespace(objects=objects),
                                  evaluated_depsgraph_get=lambda: None)
        result = blender_facts.facts(context, ["A", "B", "C"])
        self.assertEqual([entry["status"] for entry in result["objects"]],
                         ["ambiguous", "inspect_active_mode", "missing_in_view_layer"])


@unittest.skipUnless(BLENDER, "Set BLENDER_BIN or put blender on PATH for integration tests")
class BlenderIntegration(unittest.TestCase):
    def query(self, *names, extra=""):
        # Use the default cube and an in-memory modifier. Never open or save a project.
        setup = ("import bpy; cube=bpy.context.active_object; cube.name='Sample'; "
                 "cube.modifiers.new('demo','SUBSURF').levels=1; "
                 "bpy.context.scene.frame_set(7); cube.location.x=3; bpy.context.view_layer.update()")
        res = subprocess.run([BLENDER, "--background", "--factory-startup", "--disable-autoexec",
                              "--python-exit-code", "1", "--python-expr", setup + extra,
                              "--python", str(SCRIPT), "--", *names],
                             capture_output=True, check=True, timeout=60)
        return json.loads(next(line.removeprefix(b"TRAFFIC_SAVER_FACTS ") for line in res.stdout.splitlines()
                               if line.startswith(b"TRAFFIC_SAVER_FACTS ")))

    def test_counts_and_evaluated_mesh(self):
        result = self.query("Sample", "NotPresent")
        self.assertEqual(result["frame"], 7)
        self.assertEqual(result["counts"]["MESH"], 1)
        cube, missing = result["objects"]
        self.assertEqual(cube["world_origin"], [3, 0, 0])
        self.assertEqual(cube["base_mesh"]["faces"], 6)
        self.assertEqual(cube["evaluated_mesh"]["faces"], 24)
        self.assertEqual(missing["status"], "missing_in_view_layer")

    def test_counts_only_without_names(self):
        result = self.query()
        self.assertEqual(result["counts"]["MESH"], 1)
        self.assertEqual(result["objects"], [])

    def test_hidden_evaluation_is_not_reported_as_current(self):
        result = self.query("Sample", extra="; cube.hide_viewport=True; cube.location.x=13; "
                            "cube.modifiers[0].levels=3; bpy.context.view_layer.update()")
        item, = result["objects"]
        self.assertEqual(item["status"], "inspect_hidden_object")
        self.assertNotIn("world_origin", item)
        self.assertNotIn("evaluated_mesh", item)


if __name__ == "__main__":
    unittest.main()
