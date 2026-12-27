"""Run approved calendar cases with real model calls and disposable test databases."""
import argparse
import asyncio
import hashlib
import io
import json
import os
from pathlib import Path
import re
import secrets
import shlex
import tarfile

ROOT = Path(__file__).resolve().parents[1]
GROUPS = ("C", "P", "E", "I")


def bundle(plan, replay_stage=False):
    archive = io.BytesIO()
    sources = [ROOT / "qa/calendar_isolated_worker.py", ROOT / "qa/ha_qa_cases.py",
               ROOT / "qa/ha_memory_auto.py", ROOT / "qa/ha_regression.py",
               ROOT / "tests/test_integrated_llm_calendar.py",
               *sorted((ROOT / "custom_components/nabu_recall").glob("*.py"))]
    with tarfile.open(fileobj=archive, mode="w") as tar:
        for path in sources:
            raw = path.read_bytes()
            info = tarfile.TarInfo(str(path.relative_to(ROOT)))
            info.size = len(raw)
            tar.addfile(info, io.BytesIO(raw))
        payload = json.dumps({"cases": plan, "replay_stage": replay_stage}, ensure_ascii=False).encode()
        info = tarfile.TarInfo("plan.json")
        info.size = len(payload)
        tar.addfile(info, io.BytesIO(payload))
    return archive.getvalue()


def execute(plan, output, *, replay_stage=False, print_cases=True):
    import deploy

    deploy.vm_console.verify()
    data = bundle(plan, replay_stage)
    stage = "/tmp/nabu-calendar-isolated-" + secrets.token_hex(8)
    if deploy.guest(f"mkdir -m700 {stage} && echo READY") != "READY":
        raise RuntimeError("QA_SANDBOX_STAGE_FAILED")
    shell = (
        'set -eu; tmp=$(mktemp -d /tmp/nabu-calendar.XXXXXX); trap \'rm -rf "$tmp"\' EXIT; '
        'tar -xf - -C "$tmp"; cd "$tmp"; '
        'export PYTHONDONTWRITEBYTECODE=1 PYTHONPATH="$tmp/tests:$tmp/qa:/app"; '
        '/venv/bin/python -u "$tmp/qa/calendar_isolated_worker.py"'
    )
    try:
        deploy.transfer(data, hashlib.sha256(data).hexdigest(), stage)
        raw = deploy.guest(f"docker exec -i {deploy.APP_CONTAINER} sh -ec {shlex.quote(shell)} < {stage}/app.tar", 1100)
        reports = [json.loads(line.split("=", 1)[1]) for line in raw.splitlines() if line.startswith("QA_JSON=")]
        errors = [line for line in raw.splitlines() if re.fullmatch(r"QA_ERROR=[A-Za-z0-9_]+", line)]
    finally:
        deploy.guest(f"rm -f {stage}/app.tar && rmdir {stage}")
    with os.fdopen(os.open(output, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600), "w", encoding="utf-8") as file:
        json.dump({"cases": reports, "errors": errors}, file, ensure_ascii=False, indent=2)
    if print_cases:
        for row in reports:
            print(row["id"], row["status"], row["reason"])
    if errors:
        print(*errors)
    return int(len(reports) != len(plan) or bool(errors) or any(row["status"] == "FAIL" for row in reports))


def main():
    from ha_memory_auto import approved

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--groups", default="P")
    parser.add_argument("--cases", help="Jóváhagyott esetazonosítók, vesszővel elválasztva")
    parser.add_argument("--replay-stage", action="store_true",
                        help="A rögzített hibás C15 stage hívás után a valódi modell korrigálhat")
    parser.add_argument("--live", action="store_true")
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    groups = tuple(args.groups.split(","))
    if set(groups) - set(GROUPS):
        parser.error("Az elkülönített futtató csoportjai: C,P,E,I")
    plan = approved(groups, include_split=False)
    if args.cases:
        selected = set(args.cases.split(","))
        plan = [(label, row) for label, row in plan if label in selected]
        if selected != {label for label, _ in plan}:
            parser.error("A megadott eseteknek a kiválasztott jóváhagyott csoportba kell tartozniuk")
    if args.replay_stage and [label for label, _ in plan] != ["C15"]:
        parser.error("A rögzített stage próba csak a C15 esettel használható")
    if not args.live:
        for label, case in plan:
            print(label, case["question"])
        return 0
    if not args.output:
        parser.error("--live esetén szükséges az --output")
    return execute(plan, args.output, replay_stage=args.replay_stage)


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except Exception as error:
        print("QA_ERROR", getattr(error, "code", type(error).__name__))
        raise SystemExit(1) from None
