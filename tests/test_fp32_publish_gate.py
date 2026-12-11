"""Registry publication must only use successful, matching development CI."""
import copy
import sys
import unittest
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"qa"))
from fp32_publish_gate import validate


class PublishGateTests(unittest.TestCase):
    def setUp(self):
        self.repo="hollosipeti/nabu-recall"
        self.sha="a"*40
        self.package={"id":1,"head_sha":self.sha,
                      "head_branch":"dev-4.1.0-hybrid-search",
                      "name":"Native FP32 APP packaging (dev only)",
                      "status":"completed","conclusion":"success","event":"push",
                      "repository":{"full_name":self.repo},
                      "head_repository":{"full_name":self.repo}}
        self.unit=copy.deepcopy(self.package)
        self.unit.update(id=2,name="Unit tests and syntax")

    def test_exact_matching_runs(self):
        validate(self.package,self.unit,self.sha,self.repo)

    def test_failed_or_wrong_source_rejected(self):
        for key,value in (("conclusion","failure"),("status","in_progress"),
                          ("head_sha","b"*40),("head_branch","main"),
                          ("event","pull_request"),("head_repository",{"full_name":"other/repo"})):
            with self.subTest(key=key):
                altered={**self.package,key:value}
                with self.assertRaises(ValueError):
                    validate(altered,self.unit,self.sha,self.repo)
