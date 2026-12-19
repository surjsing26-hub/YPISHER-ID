import os
from pathlib import Path
from urllib.parse import urlsplit

BASE_DIR = Path(__file__).resolve().parent
DATA_DIR = Path(os.environ.get("FISHER_DATA_DIR", BASE_DIR / "data")).expanduser()
REPORTS_DIR = Path(os.environ.get("FISHER_REPORTS_DIR", BASE_DIR / "reports")).expanduser()
DATABASE_PATH = Path(os.environ.get("FISHER_DATABASE", DATA_DIR / "fisher-guide.sqlite3")).expanduser()
ANALYTICS_RETENTION_DAYS = int(os.environ.get("FISHER_ANALYTICS_RETENTION_DAYS", "30"))
LOCATION_RECORD_RETENTION_DAYS = int(os.environ.get("FISHER_LOCATION_RECORD_RETENTION_DAYS", "30"))
LOCATION_SESSION_HOURS = int(os.environ.get("FISHER_LOCATION_SESSION_HOURS", "1"))
SCREEN_SESSION_HOURS = int(os.environ.get("FISHER_SCREEN_SESSION_HOURS", "1"))
SCREEN_INACTIVE_SECONDS = int(os.environ.get("FISHER_SCREEN_INACTIVE_SECONDS", "120"))
SCREENSHOTS_DIR = Path(os.environ.get("FISHER_SCREENSHOTS_DIR", DATA_DIR / "screenshots")).expanduser()
SCREEN_STUN_URL = os.environ.get("FISHER_SCREEN_STUN_URL", "").strip()
HOST = os.environ.get("FISHER_HOST", "127.0.0.1")
PORT = int(os.environ.get("FISHER_PORT", "5000"))
PUBLIC_BASE_URL = os.environ.get("FISHER_PUBLIC_BASE_URL", "").rstrip("/")


def service_base_url():
    if not PUBLIC_BASE_URL:
        if HOST not in ("127.0.0.1", "localhost", "::1"):
            raise ValueError("The built-in service URL must use a loopback host.")
        if not isinstance(PORT, int) or isinstance(PORT, bool) or not 1 <= PORT <= 65535:
            raise ValueError("FISHER_PORT must be between 1 and 65535.")
        host = f"[{HOST}]" if ":" in HOST else HOST
        return f"http://{host}:{PORT}"
    parsed = urlsplit(PUBLIC_BASE_URL)
    if (
        parsed.scheme != "https"
        or not parsed.hostname
        or parsed.username
        or parsed.password
        or parsed.path not in ("", "/")
        or parsed.query
        or parsed.fragment
    ):
        raise ValueError("FISHER_PUBLIC_BASE_URL must be an HTTPS origin without credentials, path, query, or fragment.")
    _ = parsed.port
    return PUBLIC_BASE_URL

