"""Check each native response against Python integers using bounded batches."""
import argparse
import random
import struct
import subprocess
import sys
import time

import raw  # gen_case, expected_for, record_write, oracles: verbatim RZ-Q148

from raw import OPS, OP_CODES, expected_for, gen_case, int_of, record_write


class BatchError(RuntimeError):
    pass


def parse_results(data: bytes, n_expected: int):
    """Decode all driver results; exact count and clean EOF required."""
    out = []
    pos = 0
    while pos < len(data):
        if len(data) - pos < 9:
            raise BatchError("truncated result header at byte %d" % pos)
        op, nq, nr = struct.unpack_from("<BII", data, pos)
        pos += 9
        body = (nq + nr) * 8
        if len(data) - pos < body:
            raise BatchError("truncated result body at byte %d" % pos)
        words = struct.unpack_from("<%dQ" % (nq + nr), data, pos)
        pos += body
        out.append((op, list(words[:nq]), list(words[nq:])))
    if len(out) != n_expected:
        raise BatchError("result count %d != expected %d (EOF/count "
                         "verification failed)" % (len(out), n_expected))
    return out


def run_batch(bin_path, build, timeout, seed_base, cases_start, rng,
              batch_size):
    """One bounded batch: pack, run to EOF, verify, compare."""
    buf = bytearray()
    plan = []
    skips = 0
    for i in range(batch_size):
        tag, la, lb, wa, wb, ops = gen_case(rng, cases_start + i)
        a, b = int_of(wa), int_of(wb)
        skips += 7 - len(ops)  # divrem omitted iff b == 0, counted
        for op_code in ops:
            name = OPS[op_code]
            exp_q, exp_r = expected_for(name, a, b)
            record_write(buf, op_code, wa, wb)
            plan.append((cases_start + i, tag, name, wa, wb, exp_q, exp_r))
    t0 = time.time()
    try:
        proc = subprocess.run([bin_path], input=bytes(buf),
                              stdout=subprocess.PIPE,
                              stderr=subprocess.PIPE, timeout=timeout)
    except subprocess.TimeoutExpired:
        raise BatchError("driver timeout after %ds on %d cases"
                         % (timeout, batch_size))
    dt = time.time() - t0
    if proc.returncode != 0:
        raise BatchError("driver exit %d: %s"
                         % (proc.returncode,
                            proc.stderr.decode("utf-8", "replace")[:300]))
    results = parse_results(proc.stdout, len(plan))
    for (ci, tag, name, wa, wb, exp_q, exp_r), (op, gw_q, gw_r) \
            in zip(plan, results):
        want_q = raw.words_of(exp_q)
        want_r = raw.words_of(exp_r) if exp_r is not None else []
        if op != OP_CODES[name]:
            raise BatchError("case %d: op order violation (got %d, want %d)"
                             % (ci, op, OP_CODES[name]))
        if gw_q != want_q or gw_r != want_r:
            seed_idx = (seed_base, ci)
            raise BatchError(
                "case (seed,index)=%s tag=%s op=%s\n  A=%s\n  B=%s\n"
                "  got  q=%s r=%s\n  want q=%s r=%s"
                % (seed_idx, tag, name, wa[:8], wb[:8], gw_q[:8], gw_r[:8],
                   want_q[:8], want_r[:8]))
    return len(plan), skips, dt


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--bin", required=True)
    ap.add_argument("--build", default="hw")
    ap.add_argument("--verbose",action="store_true")
    ap.add_argument("--seed-start", type=int, default=1000)
    ap.add_argument("--pairs", type=int, default=1000)
    ap.add_argument("--batch", type=int, default=64)
    ap.add_argument("--timeout", type=float, default=120.0)
    args = ap.parse_args()
    if args.batch <= 0 or args.pairs <= 0:
        ap.error("batch and pairs must be positive")

    rng = random.Random(args.seed_start)
    seed_base = args.seed_start
    total_ops = total_skips = 0
    cases_done = 0
    t_start = time.time()
    try:
        while cases_done < args.pairs:
            n = min(args.batch, args.pairs - cases_done)
            ops, skips, dt = run_batch(args.bin, args.build, args.timeout,
                                       seed_base, cases_done, rng, n)
            cases_done += n
            total_ops += ops
            total_skips += skips
            if args.verbose: print("batch cases=%d..%d ops=%d skips=%d t=%.2fs OK"
                  % (seed_base + cases_done - n, seed_base + cases_done - 1,
                     ops, skips, dt), flush=True)
    except BatchError as e:
        print("MISMATCH/ERROR: %s" % e, file=sys.stderr)
        print("DONE build=%s pairs_checked=%d ops=%d wall=%.1fs STATUS=FAIL"
              % (args.build, cases_done, total_ops, time.time() - t_start),
              flush=True)
        return 1
    print("DONE build=%s seed=%d pairs=%d ops=%d skips_divrem_b0=%d "
          "wall=%.1fs STATUS=OK"
          % (args.build, seed_base, cases_done,
             total_ops, total_skips, time.time() - t_start), flush=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())
