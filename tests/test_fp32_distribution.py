"""Fail closed on mismatched architecture, tag, or model provenance."""
import sys
import tempfile
import unittest
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"qa"))
from fp32_distribution_verify import expected,model_hashes,MODEL_FILES


class DistributionTests(unittest.TestCase):
    def test_exact_identity(self):
        image={"Architecture":"arm64","Os":"linux","Id":"sha256:"+"a"*64,
               "RepoTags":["ghcr.io/hollosipeti/nabu-recall-dev-aarch64:4.1.0-alpha.1"]}
        result=expected("aarch64","4.1.0-alpha.1","b"*40,image)
        self.assertEqual(result["image_id"],image["Id"])
        with self.assertRaises(ValueError):
            expected("amd64","4.1.0-alpha.1","b"*40,image)
        with self.assertRaises(ValueError):
            expected("aarch64","4.0.7","b"*40,image)

    def test_model_manifest_complete(self):
        with tempfile.TemporaryDirectory() as tmp:
            path=Path(tmp)/"SHA256SUMS"
            path.write_text("".join("a"*64+"  "+name+"\n" for name in sorted(MODEL_FILES)))
            self.assertEqual(set(model_hashes(path)),MODEL_FILES)
            path.write_text("a"*64+"  model.fp32.onnx\n")
            with self.assertRaises(ValueError):
                model_hashes(path)
