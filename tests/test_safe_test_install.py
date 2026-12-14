"""Installer regression with synthetic files, never a real HA configuration."""
import json
import os
from pathlib import Path
import subprocess
import tempfile
import unittest
import zipfile

ROOT = Path(__file__).resolve().parents[1]


class SafeInstallTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.config = self.root / "config"
        self.dest = self.config / "custom_components/nabu_recall"
        self.dest.mkdir(parents=True)
        (self.dest / "manifest.json").write_text('{"domain":"nabu_recall","version":"3.4.0"}')
        (self.dest / "old.py").write_text("old")
        self.storage = self.config / ".storage"
        self.storage.mkdir()
        (self.storage / "core.config_entries").write_text("synthetic untouched configuration")
        self.bin = self.root / "bin"
        self.bin.mkdir()
        self.archive = self.root / "fixture.zip"
        self.script = self.root / "install.sh"
        self.script.write_text((ROOT / "install_integration.sh").read_text().replace("/config", str(self.config)))
        self.command("curl", """#!/bin/sh
while [ "$#" -gt 0 ]; do
  if [ "$1" = "-o" ]; then shift; cp "$FIXTURE_ARCHIVE" "$1"; exit; fi
  shift
done
exit 1
""")
        self.env = {**os.environ, "PATH": str(self.bin) + ":" + os.environ["PATH"],
                    "FIXTURE_ARCHIVE": str(self.archive)}

    def command(self, name, content):
        path = self.bin / name
        path.write_text(content)
        path.chmod(0o755)

    def fixture(self, branch="alpha-4.0.0", version="4.0.0-alpha.28"):
        with zipfile.ZipFile(self.archive, "w") as archive:
            prefix = f"nabu-recall-{branch}/custom_components/nabu_recall/"
            archive.writestr(prefix + "manifest.json", json.dumps({"domain":"nabu_recall","version":version}))
            archive.writestr(prefix + "new.py", "new")

    def run_install(self, *args):
        return subprocess.run(["sh", str(self.script), *args], env=self.env, capture_output=True, text=True, timeout=15)

    def unchanged(self):
        self.assertEqual((self.dest / "old.py").read_text(), "old")
        self.assertEqual((self.storage / "core.config_entries").read_text(), "synthetic untouched configuration")

    def test_final_main_install_preserves_configuration(self):
        self.fixture("main", "4.0.8")
        result = self.run_install("main")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual((self.dest / "new.py").read_text(), "new")
        self.assertEqual((self.storage / "core.config_entries").read_text(), "synthetic untouched configuration")

    def test_release_branch_still_requires_explicit_test_opt_in(self):
        self.fixture("release-4.0.0", "4.0.0")
        self.assertNotEqual(self.run_install("release-4.0.0").returncode, 0)
        self.unchanged()

    def test_rollback_branch_is_allowed(self):
        self.fixture("stable-3.4.0-before-4.0.0", "3.4.0")
        result = self.run_install("stable-3.4.0-before-4.0.0")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(json.loads((self.dest / "manifest.json").read_text())["version"], "3.4.0")

    def test_new_patch_alpha_requires_opt_in_on_both_branches(self):
        for branch in ("alpha-4.0.1", "alpha-3.3.0-3"):
            self.fixture(branch, "4.0.1-alpha.1")
            self.assertNotEqual(self.run_install(branch).returncode, 0)
            self.unchanged()

    def test_patch_rollback_branch_is_allowed(self):
        self.fixture("stable-4.0.0-before-4.0.1", "4.0.0")
        result = self.run_install("stable-4.0.0-before-4.0.1")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(json.loads((self.dest / "manifest.json").read_text())["version"], "4.0.0")
        self.assertEqual((self.storage / "core.config_entries").read_text(), "synthetic untouched configuration")

    def test_explicit_opt_in(self):
        self.fixture()
        self.assertNotEqual(self.run_install("alpha-4.0.0").returncode, 0)
        self.unchanged()

    def test_existing_channel_alpha_also_requires_opt_in(self):
        self.fixture("alpha-3.3.0-3")
        self.assertNotEqual(self.run_install("alpha-3.3.0-3").returncode, 0)
        self.unchanged()

    def test_success_preserves_previous_files_and_configuration(self):
        self.fixture()
        result = self.run_install("alpha-4.0.0", "--test")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual((self.dest / "new.py").read_text(), "new")
        self.assertFalse((self.dest / "old.py").exists())
        backups = list((self.config / "nabu_recall_backups").glob("nabu_recall.*"))
        self.assertEqual(len(backups), 1)
        self.assertEqual((backups[0] / "old.py").read_text(), "old")
        self.assertEqual((self.storage / "core.config_entries").read_text(), "synthetic untouched configuration")

    def test_failed_stage_copy_does_not_move_current_integration(self):
        self.fixture()
        self.command("cp", '#!/bin/sh\nif [ "$1" = "-R" ]; then exit 1; fi\nexec /bin/cp "$@"\n')
        self.assertNotEqual(self.run_install("alpha-4.0.0", "--test").returncode, 0)
        self.unchanged()

    def test_failed_final_move_rolls_back(self):
        self.fixture()
        self.command("mv", '#!/bin/sh\ncase "$1" in */.stage.*/nabu_recall) exit 1;; esac\nexec /bin/mv "$@"\n')
        self.assertNotEqual(self.run_install("alpha-4.0.0", "--test").returncode, 0)
        self.unchanged()

    def test_lock_rejects_concurrent_install(self):
        self.fixture()
        lock = self.config / "nabu_recall_backups/.install.lock"
        lock.mkdir(parents=True)
        self.assertNotEqual(self.run_install("alpha-4.0.0", "--test").returncode, 0)
        self.unchanged()
        self.assertTrue(lock.is_dir())

    def test_41_alpha_requires_explicit_test_on_existing_channel(self):
        self.fixture("alpha-3.3.0-3","4.1.0-alpha.4")
        self.assertNotEqual(self.run_install("alpha-3.3.0-3").returncode,0)
        self.unchanged()

    def test_41_development_branch_requires_explicit_test(self):
        self.fixture("dev-4.1.0-hybrid-search","4.1.0-alpha.4")
        self.assertNotEqual(self.run_install("dev-4.1.0-hybrid-search").returncode,0)
        self.unchanged()

    def test_408_candidate_requires_explicit_test(self):
        self.fixture("release-4.0.8","4.0.8")
        self.assertNotEqual(self.run_install("release-4.0.8").returncode,0)
        self.unchanged()

    def test_future_4x_alpha_requires_opt_in(self):
        self.fixture("alpha-3.3.0-3","4.2.3-alpha.1")
        self.assertNotEqual(self.run_install("alpha-3.3.0-3").returncode,0)
        self.unchanged()


    def test_diagnostics_development_branch_requires_explicit_test(self):
        self.fixture("dev-4.1.0-diagnostics","4.1.0-alpha.7")
        self.assertNotEqual(self.run_install("dev-4.1.0-diagnostics").returncode,0)
        self.unchanged()

    def test_contextual_dev_requires_test_opt_in(self):
        self.fixture("dev-4.1.0-contextual","4.1.0-alpha.8")
        self.assertNotEqual(self.run_install("dev-4.1.0-contextual").returncode,0)
        self.unchanged()
