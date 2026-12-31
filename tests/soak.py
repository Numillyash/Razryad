"""Bounded differential run. Logs only fully checked seeds. No scheduling."""
import argparse
from collections import Counter
from datetime import datetime, timezone
import json
from pathlib import Path
import subprocess
import time
from corpus import cases


def verify(driver, rows, seed, timeout):
    request = "".join(x+"\n" for x,_ in rows).encode("ascii")
    p = subprocess.run([driver],input=request,capture_output=True,timeout=timeout)
    if p.returncode:
        raise RuntimeError((driver.name, seed, p.returncode, p.stderr[:300]))
    lines = p.stdout.splitlines()
    if len(lines)!=len(rows):
        raise ValueError((driver,seed,"line count",len(lines),len(rows)))
    for i,((x,y),got) in enumerate(zip(rows,lines)):
        if y.encode("ascii")!=got:
            raise ValueError((driver,seed,i,x[:120],y[:120],got[:120]))


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("drivers",nargs="+",type=Path)
    parser.add_argument("--seed",type=int,default=145)
    parser.add_argument("--count",type=int,default=512)
    parser.add_argument("--batches",type=int,default=1)
    parser.add_argument("--until",type=datetime.fromisoformat,help="stop before ISO time with UTC offset")
    parser.add_argument("--log",required=True,type=Path,help="new JSONL file")
    args=parser.parse_args()
    if args.count<=0 or args.batches<=0 or (args.until and not args.until.tzinfo):
        parser.error("positive sizes and timezone-aware deadline required")
    drivers=[p.resolve(strict=True) for p in args.drivers]
    if len(set(drivers))!=len(drivers):
        parser.error("duplicate driver")
    deadline=args.until.timestamp() if args.until else float("inf")
    total=Counter()
    try:
        log_file = args.log.open("x", encoding="ascii")
    except FileExistsError:
        parser.error(f"log already exists: {args.log}; choose a new path")
    with log_file as log:
        for seed in range(args.seed,args.seed+args.batches):
            if time.time()+30>=deadline:
                break
            rows=list(cases(seed,args.count))
            if len(rows)!=args.count:
                raise ValueError("incomplete oracle")
            ops=Counter(x.split(" ",1)[0] for x,_ in rows)
            for driver in drivers:
                remaining=deadline-time.time()
                if remaining<3:
                    print("deadline; partial batch excluded")
                    return
                try:
                    verify(driver,rows,seed,min(180,remaining))
                except subprocess.TimeoutExpired:
                    if time.time()>=deadline:
                        print("deadline; partial batch excluded")
                        return
                    raise
            total.update(ops)
            stamp=datetime.now(timezone.utc).isoformat()
            print(json.dumps(dict(seed=seed,drivers=len(drivers),ops=ops,utc=stamp)),file=log,flush=True)
            if (seed-args.seed)%100==0:
                print(stamp,seed,sum(total.values()),flush=True)
    print("verified per driver",sum(total.values()),dict(total))


if __name__=="__main__":
    main()
