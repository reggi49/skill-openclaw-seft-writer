import os
import glob
import time
import logging
from logging.handlers import TimedRotatingFileHandler

# logs/ ada di root project (satu level di atas folder core/)
BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
LOG_DIR = os.path.join(BASE_DIR, "logs")
LOG_FILE = os.path.join(LOG_DIR, "writer-kodeabc.log")

os.makedirs(LOG_DIR, exist_ok=True)


def cleanup_old_logs(days: int = 7):
    """Hapus semua file log yang lebih tua dari `days` hari agar folder tidak menumpuk.
    Mencakup juga file log lama (mis. lucy.log) dan hasil rotasi."""
    cutoff = time.time() - days * 86400
    removed = []
    for path in glob.glob(os.path.join(LOG_DIR, "*.log*")):
        try:
            if os.path.isfile(path) and os.path.getmtime(path) < cutoff:
                os.remove(path)
                removed.append(os.path.basename(path))
        except OSError:
            pass
    return removed


_LOGGER = None


def get_logger(name: str = "writer-kodeabc", days: int = 7) -> logging.Logger:
    """Logger terpusat: tulis ke file + console sekaligus.
    Rotasi tiap tengah malam, hanya simpan `days` hari terakhir (auto-hapus >7 hari)."""
    global _LOGGER
    if _LOGGER is not None:
        return _LOGGER

    # Bersihkan log lama dulu setiap kali proses dimulai
    cleanup_old_logs(days)

    logger = logging.getLogger(name)
    logger.setLevel(logging.INFO)
    logger.propagate = False

    if not logger.handlers:
        fmt = logging.Formatter(
            "[%(asctime)s] [%(levelname)s] %(message)s", "%Y-%m-%d %H:%M:%S"
        )

        # File handler dengan rotasi harian; backupCount=days -> file >7 hari dihapus otomatis
        fh = TimedRotatingFileHandler(
            LOG_FILE, when="midnight", backupCount=days, encoding="utf-8"
        )
        fh.setFormatter(fmt)
        logger.addHandler(fh)

        # Console handler agar tetap bisa dipantau real-time / ditangkap openclaw
        ch = logging.StreamHandler()
        ch.setFormatter(fmt)
        logger.addHandler(ch)

    _LOGGER = logger
    return logger
