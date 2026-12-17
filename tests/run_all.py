"""Jalankan seluruh suite: python -m tests.run_all"""
import subprocess
import sys

MODULES = ["tests.test_engine", "tests.test_thickness", "tests.test_batch",
           "tests.test_line_pump", "tests.test_relief",
           "tests.test_control_valve",
           "tests.test_relief_twophase", "tests.test_sanitary",
           "tests.test_support", "tests.test_insulation"]

failed = 0
for m in MODULES:
    print("\n" + "=" * 62)
    print("  {}".format(m))
    print("=" * 62)
    rc = subprocess.call([sys.executable, "-u", "-m", m])
    if rc != 0:
        failed += 1
print("\n{} of {} suites failed".format(failed, len(MODULES)))
sys.exit(1 if failed else 0)
