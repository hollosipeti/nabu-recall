"""Offline distribution provenance check; no registry write or HA mutation."""
import argparse
import json
from pathlib import Path
import re

ARCH = {"amd64":"amd64","aarch64":"arm64"}
MODEL_FILES = {"model.fp32.onnx","tokenizer.json","encoder.json","UPSTREAM_MODEL_CARD.md","UPSTREAM_LICENSE.txt"}


def model_hashes(manifest):
    hashes={}
    for line in manifest.read_text(encoding="utf-8").splitlines():
        digest,name=line.split(None,1)
        if not re.fullmatch(r"[a-f0-9]{64}",digest) or name in hashes:
            raise ValueError("Invalid model digest")
        hashes[name]=digest
    if set(hashes)!=MODEL_FILES:
        raise ValueError("Unexpected model file set")
    return hashes


def expected(arch,version,commit,inspect):
    if arch not in ARCH or not re.fullmatch(r"4\.1\.0-alpha\.\d+",version) or not re.fullmatch(r"[a-f0-9]{40}",commit):
        raise ValueError("Invalid candidate identity")
    tag=f"ghcr.io/hollosipeti/nabu-recall-dev-{arch}:{version}"
    if inspect["Architecture"]!=ARCH[arch] or inspect["Os"]!="linux" or tag not in inspect["RepoTags"]:
        raise ValueError("Image architecture or tag mismatch")
    if not re.fullmatch(r"sha256:[a-f0-9]{64}",inspect["Id"]):
        raise ValueError("Invalid image ID")
    return {"architecture":arch,"version":version,"commit":commit,
            "tag":tag,"image_id":inspect["Id"],
            "model_revision":"fd1525a9fd15316a2d503bf26ab031a61d056e98"}


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action",choices=("create","check"))
    parser.add_argument("--directory",type=Path,required=True)
    parser.add_argument("--arch",required=True)
    parser.add_argument("--version",required=True)
    parser.add_argument("--commit",required=True)
    parser.add_argument("--model-manifest",type=Path)
    args=parser.parse_args()
    directory=args.directory
    inspect=json.loads((directory/"image-inspect.json").read_text())
    base=expected(args.arch,args.version,args.commit,inspect)
    if args.action=="create":
        if args.model_manifest is None:
            parser.error("--model-manifest required")
        base["model_sha256"]=model_hashes(args.model_manifest)
        (directory/"provenance.json").write_text(json.dumps(base,indent=2)+"\n")
    else:
        actual=json.loads((directory/"provenance.json").read_text())
        hashes=actual.pop("model_sha256")
        if actual!=base or set(hashes)!=MODEL_FILES or not all(re.fullmatch(r"[a-f0-9]{64}",v) for v in hashes.values()):
            raise ValueError("Distribution provenance mismatch")
        if not (directory/"image.tar.gz").is_file():
            raise ValueError("Missing image archive")
    print("FP32_DISTRIBUTION",json.dumps(base))


if __name__=="__main__":
    main()
