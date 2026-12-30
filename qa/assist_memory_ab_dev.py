"""Run the isolated, model-matched Assist experiment on the verified ha-dev VM."""
import argparse
import asyncio
import hashlib
import io
import json
from pathlib import Path
import secrets
import shlex
import tarfile

import deploy
import virtual_home
from assist_memory_ab import run

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--voice",action="store_true")
    parser.add_argument("--routing",action="store_true")
    parser.add_argument("--repeats",type=int,default=1,choices=range(1,6))
    args=parser.parse_args()
    if args.routing and args.voice:
        parser.error("--routing measures full text Assist only")
    deploy.vm_console.verify()
    assert asyncio.run(deploy.status.ha_status())[1:]==("5.2.3","started","5.2.9")
    assert Path("qa/ASSIST_AB_PONTOZAS_529_HU.md").is_file()
    nonce=secrets.token_hex(4)
    stage="/tmp/nabu-assist-ab-stage-"+nonce
    inside="/tmp/nabu-assist-ab-"+nonce
    token=secrets.token_hex(32)
    outputs=Path("/tmp/nabu-assist-ab-results")/nonce
    outputs.mkdir(mode=0o700,parents=True)
    print("DEV mérési fájlok:",outputs,flush=True)
    payload_io=io.BytesIO()
    with tarfile.open(fileobj=payload_io,mode="w") as archive:
        for name in ("assist_memory_ab_bridge.py","recall_shadow_validity.py","recall_shadow_benchmark.py","recall_ab_routing.py"):
            data=Path("qa",name).read_bytes()
            info=tarfile.TarInfo(name)
            info.size=len(data)
            archive.addfile(info,io.BytesIO(data))
    payload=payload_io.getvalue()
    container=deploy.APP_CONTAINER
    assert deploy.guest(f"mkdir -m700 {stage} && echo READY")=="READY"
    try:
        deploy.transfer(payload,hashlib.sha256(payload).hexdigest(),stage)
        assert deploy.guest(f"docker exec {container} mkdir -m700 {inside} && "
                           f"docker exec -i {container} tar -xf - -C {inside} < {stage}/app.tar && echo READY")=="READY"
        for mode in ("reference","combined"):
            routing=" --routing" if args.routing else ""
            code=(f"echo $$ > {inside}/{mode}.pid; export NABU_AB_TOKEN={token} PYTHONPATH=/app; "
                  f"exec /venv/bin/python -u {inside}/assist_memory_ab_bridge.py --mode {mode} "
                  f"--directory {inside}/{mode}{routing} > {inside}/{mode}.log 2>&1")
            deploy.guest(f"docker exec -d {container} sh -c "+shlex.quote(code))
        for mode in ("reference","combined"):
            probe=(f"for i in 1 2 3 4 5 6 7 8 9 10; do if test -r {inside}/{mode}/fixture.json; "
                   f"then cat {inside}/{mode}/fixture.json; exit 0; fi; sleep 1; done; "
                   f"tail -4 {inside}/{mode}.log")
            value=deploy.guest(f"docker exec {container} sh -c "+shlex.quote(probe),25)
            print("Elkülönített DEV fixture",mode,value,flush=True)
            assert json.loads(value)["current"]>=200
        ha_token=(Path.home()/".config/nabu-dev/ha-token").read_text().strip()
        virtual={eid:spec[2] for eid,spec in virtual_home.entities.items() if eid.startswith("light.")}
        asyncio.run(run(deploy.status.HA,ha_token,token,virtual,outputs/"assist.json",voice=args.voice,repeats=args.repeats,routing=args.routing))
    finally:
        for mode in ("reference","combined"):
            read=f"test ! -f {inside}/{mode}/samples.jsonl || cat {inside}/{mode}/samples.jsonl"
            lines=deploy.guest(f"docker exec {container} sh -c "+shlex.quote(read))
            (outputs/(mode+"-bridge.jsonl")).write_text(lines+"\n")
        stop=(f"for mode in reference combined; do if test -r {inside}/$mode.pid; then "
              f"pid=$(cat {inside}/$mode.pid); "
              f"if test -r /proc/$pid/cmdline && grep -aqF {inside}/assist_memory_ab_bridge.py /proc/$pid/cmdline; "
              f"then kill $pid; fi; fi; done; sleep 1; rm -rf {inside}")
        deploy.guest(f"docker exec {container} sh -c "+shlex.quote(stop))
        deploy.guest(f"rm -rf {stage}")

if __name__=="__main__":
    try:
        main()
    except Exception as exc:
        import traceback
        frame=traceback.extract_tb(exc.__traceback__)[-1]
        print(type(exc).__name__,Path(frame.filename).name,frame.lineno,
              str(exc) if type(exc) is RuntimeError else "",flush=True)
        raise SystemExit(1)
