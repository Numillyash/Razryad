"""Only run locally built probes: semihosting is enabled for SYS_EXIT_EXTENDED."""
import json
import subprocess
import sys

p = subprocess.run([sys.argv[1], "-M", "esp32c3", "-nographic", "-monitor", "none",
                    "-semihosting-config", "enable=on,target=native", "-kernel", sys.argv[2]],
                   capture_output=True, timeout=15)
if not 64 <= p.returncode <= 90:
    raise RuntimeError((p.returncode, p.stderr[-300:]))
print(json.dumps({"status": p.returncode - 64}))
