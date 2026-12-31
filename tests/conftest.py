import os
import sys
import tempfile
from pathlib import Path

# Isolated database and fast hashing for tests; must be set before imports.
_TMP = Path(tempfile.mkdtemp(prefix="eyenova_tests_"))
os.environ["EYENOVA_DB_PATH"] = str(_TMP / "test.db")
os.environ["EYENOVA_PBKDF2_ITERATIONS"] = "1000"
os.environ["EYENOVA_KEY_PATH"] = str(_TMP / "test_secret.key")
os.environ["EYENOVA_MODEL_DIR"] = str(_TMP / "models")

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))
