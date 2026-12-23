"""Run every test file:  python tests/run_all.py"""
import os, subprocess, sys

HERE = os.path.dirname(os.path.abspath(__file__))
results = {}
for name in ("test_booking.py", "test_steps.py", "test_security_and_pages.py", "test_v5.py"):
    print(f"\n===== {name}")
    results[name] = subprocess.run([sys.executable, os.path.join(HERE, name)]).returncode == 0

print("\n===== Summary")
for name, passed in results.items():
    print(("PASS  " if passed else "FAIL  ") + name)
sys.exit(0 if all(results.values()) else 1)
