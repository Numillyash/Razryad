"""Only run locally built probes: semihosting is enabled for SYS_EXIT_EXTENDED."""
import json
import re
import subprocess
import sys

clock = ["-icount", "shift=0,sleep=off"] if len(sys.argv)>3 else []
p = subprocess.run([sys.argv[1], *clock, "-M", "esp32c3", "-nographic", "-monitor", "none",
                    "-semihosting-config", "enable=on,target=native", "-kernel", sys.argv[2]],
                   capture_output=True, timeout=120)
if not 64 <= p.returncode <= 90:
    raise RuntimeError((p.returncode, p.stderr[-300:]))
print(json.dumps({"status": p.returncode - 64,
                  "stamps": [int(v,16) for v in re.findall(rb"RZ:([0-9a-f]{8})",p.stderr)]}))
