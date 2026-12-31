"""Check every EyeNova function from the terminal.

    python scripts/system_check.py            all functions
    python scripts/system_check.py --camera   also take one test picture with the laptop camera (not saved)
"""

import logging
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
logging.disable(logging.WARNING)  # Streamlit warns when its helpers are used outside the app
if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")

from utils.selftest import laptop_camera, run_all  # noqa: E402


def main() -> int:
    rows = run_all()
    if "--camera" in sys.argv[1:]:
        cam = laptop_camera()
        rows.append({"area": "Camera", "name": "Laptop camera", "ok": cam["ok"], "detail": cam["detail"], "seconds": 0})
    for r in rows:
        print(f"[{'PASS' if r['ok'] else 'FAIL'}] {r['area']}: {r['name']} - {r['detail']}")
    failed = sum(not r["ok"] for r in rows)
    print(f"\n{len(rows) - failed} of {len(rows)} checks passed.")
    return 1 if failed else 0


if __name__ == "__main__":
    raise SystemExit(main())
