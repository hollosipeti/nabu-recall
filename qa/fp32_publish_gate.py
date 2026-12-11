"""Validate successful matching CI runs before publishing development images."""
import argparse
import json
from pathlib import Path
import re


def validate_run(run, *, commit, branch, name, repo):
    expected={"head_sha":commit,"head_branch":branch,"name":name,
              "status":"completed","conclusion":"success","event":"push"}
    if any(run.get(key)!=value for key,value in expected.items()):
        raise ValueError("CI run does not match the successful candidate")
    if run.get("head_repository",{}).get("full_name")!=repo:
        raise ValueError("CI run originates from another repository")
    if run.get("repository",{}).get("full_name")!=repo:
        raise ValueError("CI run belongs to another repository")


def validate(packaging,unit,commit,repo):
    if not re.fullmatch(r"[a-f0-9]{40}",commit):
        raise ValueError("Invalid source commit")
    branch="dev-4.1.0-hybrid-search"
    validate_run(packaging,commit=commit,branch=branch,
                 name="Native FP32 APP packaging (dev only)",repo=repo)
    validate_run(unit,commit=commit,branch=branch,name="Unit tests and syntax",repo=repo)
    if packaging["id"]==unit["id"]:
        raise ValueError("Distinct CI runs required")


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--packaging",type=Path,required=True)
    parser.add_argument("--unit",type=Path,required=True)
    parser.add_argument("--commit",required=True)
    parser.add_argument("--repo",required=True)
    args=parser.parse_args()
    validate(json.loads(args.packaging.read_text()),json.loads(args.unit.read_text()),
             args.commit,args.repo)
    print("PUBLISH_CI_GATE_OK",args.commit)
