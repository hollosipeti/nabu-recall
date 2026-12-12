"""Release keeps the existing HAOS app identity and stored data location."""
import json
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]

class MainlineReleaseTests(unittest.TestCase):
    def test_same_stable_addon_slug(self):
        config=(ROOT/"nabu_recall"/"config.yaml").read_text(encoding="utf-8")
        self.assertIn("slug: nabu_recall\n",config)
        version=json.loads((ROOT/"custom_components/nabu_recall/manifest.json").read_text())["version"]
        self.assertEqual(version, "4.1.0-alpha.2")
        self.assertIn(f'version: "{version}"',config)
        self.assertIn("stage: experimental",config)
        self.assertNotIn("slug: nabu_recall_beta",config)

    def test_same_database_and_integration(self):
        script=(ROOT/"nabu_recall"/"run.sh").read_text(encoding="utf-8")
        self.assertIn("DB_PATH=/data/recall.sqlite3",script)
        manifest=(ROOT/"custom_components"/"nabu_recall"/"manifest.json").read_text(encoding="utf-8")
        self.assertEqual(json.loads(manifest)["version"], "4.1.0-alpha.2")
        self.assertIn('"domain":"nabu_recall"',manifest)

    def test_server_version(self):
        server=(ROOT/"nabu_recall"/"server.py").read_text(encoding="utf-8")
        version=json.loads((ROOT/"custom_components/nabu_recall/manifest.json").read_text())["version"]
        self.assertIn(f"'version': '{version}'",server)

    def test_container_includes_every_local_server_import(self):
        """Catch imports that pass host tests but crash the packaged add-on."""
        import ast
        addon = ROOT / "nabu_recall"
        source = (addon / "server.py").read_text(encoding="utf-8")
        dockerfile = (addon / "Dockerfile").read_text(encoding="utf-8")
        copied = set()
        for line in dockerfile.splitlines():
            if line.startswith("COPY ") and line.rstrip().endswith(" /app/"):
                copied.update(line.split()[1:-1])
        for node in ast.walk(ast.parse(source)):
            if isinstance(node, ast.ImportFrom) and node.level == 0:
                local_file = addon / (node.module + ".py")
                if local_file.is_file():
                    with self.subTest(module=node.module):
                        self.assertIn(local_file.name, copied)
        self.assertIn("structured_context.py", copied)

    def test_multiarchitecture_dockerfile_without_deprecated_build_yaml(self):
        addon = ROOT / "nabu_recall"
        self.assertFalse((addon / "build.yaml").exists())
        dockerfile=(addon/"Dockerfile").read_text()
        self.assertIn("FROM ghcr.io/home-assistant/base:3.22",dockerfile)
        self.assertNotIn("BUILD_FROM",dockerfile)
        config=(addon/"config.yaml").read_text()
        for arch in ("amd64","aarch64"):
            self.assertIn(f"  - {arch}",config)
        workflow=(ROOT/".github/workflows/tests.yml").read_text()
        for platform in ("linux/amd64","linux/arm64"):
            self.assertIn(platform,workflow)

    def test_supervisor_uses_verified_architecture_image(self):
        config=(ROOT/"nabu_recall/config.yaml").read_text()
        self.assertIn("image: ghcr.io/hollosipeti/nabu-recall-dev-{arch}\n",config)
        self.assertIn("recall_search_mode: legacy",config)
        workflow=(ROOT/".github/workflows/tests.yml").read_text()
        self.assertIn("SUPERVISOR_IMAGE_ID_OK",workflow)
        self.assertIn("SMOKE_MODE=shadow",workflow)
        self.assertIn("SMOKE_MODE=hybrid",workflow)
        self.assertIn("recall_search_mode: list(legacy|shadow|hybrid)",config)
