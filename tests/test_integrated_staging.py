"""Single-instance staging and rollback installer safety checks."""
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
        self.assertIn('main|stable-2026-11-24-before-v2|dev-2.0.3-qa|stable-2.0.6-before-3.0.0|stable-3.0.0-before-3.0.1|dev-3.0.1-qa|alpha-3.0.0-baseline|development-post-alpha|beta-3.1.0-1-baseline|beta-3.1.0-2-baseline|beta-3.1.0-3-baseline|beta-3.1.0-4-baseline|beta-3.1.0-5|beta-3.1.0-6|beta-3.1.0-7|beta-3.1.0-8|beta-3.1.0-9|alpha-3.2.0-1|alpha-3.2.0-2|release-3.2.0|stable-3.0.0-before-3.2.0|alpha-3.3.0-1|alpha-3.3.0-2|alpha-3.3.0-3|alpha-3.3.0|stable-3.2.0-before-3.3.0|release-3.3.0|recovery-3.3.0-baseline|recovery-3.3.0-verified-baseline|recovery-3.3.1-alpha.1|recovery-3.3.1-alpha.2|recovery-3.3.1-alpha.3|recovery-3.3.1-alpha.4|recovery-3.3.1-alpha.5|recovery-3.3.1-alpha.6|release-3.3.1|candidate-4.2.0-data-preservation)', script)
        self.assertIn('BRANCH="${1:-main}"', script)
        self.assertIn('refs/heads/${BRANCH}.zip', script)
        self.assertIn('nabu-recall-${BRANCH}/custom_components/nabu_recall', script)
        self.assertIn('BACKUP_ROOT="/config/nabu_recall_backups"', script)
        self.assertNotIn('addon_config', script)
        self.assertNotIn('nabu_recall/run.sh', script)

    def test_release_version(self):
        staging = (ROOT / "custom_components/nabu_recall/manifest.json").read_text()
        self.assertIn('"version":"4.2.0"', staging)
        self.assertIn('"domain":"nabu_recall"', staging)

if __name__ == "__main__":
    unittest.main()
