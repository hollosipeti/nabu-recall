"""Single-instance staging and rollback installer safety checks."""
import json
from pathlib import Path
import subprocess
import unittest

ROOT = Path(__file__).resolve().parents[1]

class InstallerStagingTests(unittest.TestCase):
    def test_sh_syntax(self):
        subprocess.run(["sh", "-n", str(ROOT / "install_integration.sh")],
                       check=True)

    def test_only_explicit_staging_and_stable_branches(self):
        script = (ROOT / "install_integration.sh").read_text(encoding="utf-8")
        self.assertIn('main) REF="heads/main" ;;', script)
        self.assertIn('v5.3.3|v5.3.2|v5.3.1|v5.3.0|v5.3.0-beta.1|v5.3.0-beta.2|v5.3.0-beta.3|v5.3.0-beta.4|v5.3.0-beta.5) REF="tags/$BRANCH" ;;', script)
        for ref in ("dev-2.0.3-qa", "feature/nabu-proactive", "candidate-4.2.0-data-preservation"):
            result = subprocess.run(["sh", str(ROOT/"install_integration.sh"), ref], capture_output=True)
            self.assertNotEqual(result.returncode, 0)
            self.assertIn("nem engedélyezett", result.stderr.decode())
        self.assertIn('BRANCH="${1:-main}"', script)
        self.assertIn('refs/${REF}.zip', script)
        self.assertIn('nabu-recall-${BRANCH#v}/custom_components/nabu_recall', script)
        self.assertIn('BACKUP_ROOT="/config/nabu_recall_backups"', script)
        self.assertNotIn('addon_config', script)
        self.assertNotIn('nabu_recall/run.sh', script)

    def test_release_version(self):
        staging = json.loads((ROOT / "custom_components/nabu_recall/manifest.json").read_text())
        self.assertEqual(staging["version"], "5.3.5-alpha.1")
        self.assertEqual(staging["domain"], "nabu_recall")

if __name__ == "__main__":
    unittest.main()
