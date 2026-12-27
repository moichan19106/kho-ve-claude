"""Run the offline suite in separate processes. Optional V3 input is a standalone backup."""
import argparse
import os
from pathlib import Path
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--backup", type=Path)
    args = parser.parse_args()
    env = dict(os.environ, PYTHONIOENCODING="utf-8", PYTHONUTF8="1")
    env.pop("PYTHONOPTIMIZE", None)

    def run(*command):
        subprocess.run(command, check=True, env=env, cwd=ROOT, timeout=120)

    run("node", "--test", "tests/core.test.js")
    for name in ("store_test", "isolation_test", "flow_lane_test", "headless",
                 "worker_test", "independence_test", "recovery_test", "process_test", "ui_test", "desktop_smoke"):
        print("Testing", name, flush=True)
        run(sys.executable, "-B", "tests/" + name + ".py")
    if args.backup:
        for name in ("snapshot_test", "replay_baseline"):
            run(sys.executable, "-B", "tests/" + name + ".py", args.backup.resolve(strict=True))
    print("PASS offline suite")


if __name__ == "__main__":
    main()
