"""Run with python tools/test_harmony_source.py inside a source delivery."""
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from harmony_source import source_files, unsigned_profile
from prepare_harmony_acceptance import DEFAULT_ORIGIN, stage


class HarmonySourceTests(unittest.TestCase):
    def test_strip_local_signing(self):
        profile = '{"app":{"products":[{"name":"default","signingConfig":"local",}],"signingConfigs":[{"key":"private"}]}}'
        app = json.loads(unsigned_profile(profile))["app"]
        self.assertEqual(app, {"products": [{"name": "default"}], "signingConfigs": []})

    def test_clean_project_and_repeat_build(self):
        files = dict(source_files())
        self.assertNotIn("entry/src/main/resources/rawfile/weishi-runtime.json", files)
        self.assertIn("entry/src/main/module.json5", files)
        with tempfile.TemporaryDirectory() as folder, patch("prepare_harmony_acceptance.ROOT", Path(folder)):
            project = stage(DEFAULT_ORIGIN)
            runtime = project / "entry/src/main/resources/rawfile/weishi-runtime.json"
            self.assertEqual(json.loads(runtime.read_text())["apiOrigin"], DEFAULT_ORIGIN)
            profile = project / "build-profile.json5"
            edited = profile.read_bytes() + b"\n"
            profile.write_bytes(edited)
            self.assertEqual(stage(DEFAULT_ORIGIN), project)
            self.assertEqual(profile.read_bytes(), edited)


if __name__ == "__main__":
    unittest.main()
