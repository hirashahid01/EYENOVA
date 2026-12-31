"""Create a timestamped database backup (run daily, e.g. with Task Scheduler or cron).

    python scripts/backup.py            -> backups/eyenova_YYYYmmdd_HHMM.db
    python scripts/backup.py --keep 30  -> also delete backups older than the newest 30

Patient data stays encrypted inside the backup. Store the encryption key separately.
"""

from __future__ import annotations

import argparse
import sys
from datetime import datetime
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from database import db  # noqa: E402


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--dir", default="backups")
    ap.add_argument("--keep", type=int, default=30)
    args = ap.parse_args()
    out = Path(args.dir)
    out.mkdir(parents=True, exist_ok=True)
    target = out / f"eyenova_{datetime.now():%Y%m%d_%H%M}.db"
    target.write_bytes(db.backup_bytes())
    db.audit("system", "backup_created", target.name)
    backups = sorted(out.glob("eyenova_*.db"))
    for old in backups[:-args.keep] if args.keep > 0 else []:
        old.unlink()
    print(f"Backup written: {target}")


if __name__ == "__main__":
    main()
