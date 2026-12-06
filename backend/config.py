import os
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
for line in (ROOT / '.env').read_text(encoding='utf-8-sig').splitlines() if (ROOT / '.env').exists() else []:
    if line.strip() and not line.lstrip().startswith('#') and '=' in line:
        key, value = line.split('=', 1)
        os.environ.setdefault(key.strip(), value.strip().strip('"').strip("'"))
API_KEY = os.getenv('GEMINI_API_KEY', '')
MODEL = os.getenv('GEMINI_MODEL', 'gemini-3.5-flash-lite')
DATA = Path(os.getenv('CHONKANYA_DATA_DIR', str(ROOT / 'backend' / 'data')))
PORT = int(os.getenv('CHONKANYA_PORT', '8787'))
MAX_FILE = 5 * 1024 * 1024
MAX_TOTAL = 8 * 1024 * 1024

class Problem(Exception):
    def __init__(self, message, status=400):
        super().__init__(message)
        self.status = status
