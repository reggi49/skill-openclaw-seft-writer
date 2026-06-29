import argparse
import json
import os
import sys
import time
import datetime

from dotenv import load_dotenv

# Logger terpusat (sekaligus jalankan cleanup log >7 hari saat diimport)
from core.logger import get_logger, LOG_DIR

# Modul internal
from core.scraper import scrape_data
from core.ai_engine import generate_content
from core.image_maker import generate_thumbnail
from core.publisher import publish_article, PublishError

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
ENV_PATH = "/root/.openclaw/.env"
STATUS_FILE = os.path.join(LOG_DIR, "last_run.json")

load_dotenv(dotenv_path=ENV_PATH)
log = get_logger("writer-kodeabc", days=7)


def write_status(status: dict):
    """Tulis status terstruktur agar openclaw bisa baca hasil (sukses/gagal) secara pasti."""
    try:
        with open(STATUS_FILE, "w", encoding="utf-8") as f:
            json.dump(status, f, ensure_ascii=False, indent=2)
    except OSError as e:
        log.error(f"Gagal menulis status file: {e}")


def _finish(status, start_time):
    status["elapsed_sec"] = round(time.time() - start_time, 2)
    status["finished_at"] = datetime.datetime.now().isoformat()
    write_status(status)

    if status["success"]:
        log.info(
            f"RESULT: SUCCESS | title={status['title']} | id={status['article_id']} "
            f"| {status['elapsed_sec']}s"
        )
        log.info("\U0001F389 [ALL DONE] Artikel resmi terbit!")
    else:
        log.error(
            f"RESULT: FAILED | stage={status['stage']} | reason={status['error']} "
            f"| {status['elapsed_sec']}s"
        )
    log.info("-" * 40)


def execute_lucy(topic, category, target_urls):
    start_time = time.time()
    status = {
        "topic": topic,
        "category": category,
        "target_urls": target_urls,
        "started_at": datetime.datetime.now().isoformat(),
        "success": False,
        "stage": "init",
        "title": None,
        "article_id": None,
        "error": None,
        "http_status": None,
    }

    log.info(f'\U0001F680 [START] Lucy v3 untuk topik: "{topic}"')

    if not os.getenv("GEMINI_API_KEY"):
        status["stage"] = "config"
        status["error"] = f"GEMINI_API_KEY tidak ditemukan di {ENV_PATH}"
        log.error(status["error"])
        _finish(status, start_time)
        return status

    try:
        # 1. SCRAPING
        status["stage"] = "scrape"
        combined_text, url_refs = scrape_data(target_urls)
        log.info(f"\u2705 [SCRAPE] Sukses. Sumber: {target_urls}")

        # 2. AI GENERATION
        status["stage"] = "ai"
        log.info("\U0001F9E0 [AI] Memulai generation...")
        ai_data = generate_content(topic, combined_text, url_refs)
        status["title"] = ai_data["title"]
        log.info(f"\u2705 [AI] Sukses: {ai_data['title']}")

        # 3. IMAGE MAKER
        status["stage"] = "image"
        log.info("\U0001F3A8 [IMAGE] Membuat thumbnail...")
        image_base64 = generate_thumbnail(ai_data["thumb_title"], ai_data["image_keyword"])
        log.info("\u2705 [IMAGE] Thumbnail berhasil dibuat.")

        # 4. PUBLISH
        status["stage"] = "publish"
        result = publish_article(ai_data, category, image_base64)
        status["article_id"] = result.get("article_id")
        status["http_status"] = result.get("status_code")
        status["success"] = True
        log.info(f"\u2705 [PUBLISH] Sukses (HTTP {result['status_code']}).")

    except PublishError as e:
        # Kegagalan publish: tampilkan HTTP status + body asli dari server
        status["error"] = str(e)
        status["http_status"] = e.status_code
        msg = f"\u274C [GAGAL @PUBLISH] {e}"
        if e.status_code is not None:
            msg += f" | HTTP {e.status_code}"
        if e.body:
            msg += f" | Respon server: {e.body}"
        log.error(msg)

    except Exception as e:
        # Kegagalan di tahap lain (scrape/ai/image): catat tahap persisnya
        status["error"] = f"{type(e).__name__}: {e}"
        log.error(f"\u274C [GAGAL @{status['stage'].upper()}] {status['error']}")

    _finish(status, start_time)
    return status


if __name__ == "__main__":
    print("Skrip berhasil dijalankan, mulai parsing argumen...")
    parser = argparse.ArgumentParser()
    parser.add_argument("--topic", required=True)
    parser.add_argument("--category", required=True)
    parser.add_argument("--targetUrls", required=True)
    args = parser.parse_args()

    result = execute_lucy(args.topic, args.category, args.targetUrls)
    # Exit code nyata supaya openclaw bisa deteksi gagal/sukses tanpa nebak dari log
    sys.exit(0 if result["success"] else 1)
