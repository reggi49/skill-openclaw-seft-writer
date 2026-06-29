import urllib.parse

from core.logger import get_logger

log = get_logger()

# API Scrapling terbaru: fetchers ada di scrapling.fetchers
try:
    from scrapling.fetchers import Fetcher, StealthyFetcher
except Exception as e:  # noqa: BLE001
    Fetcher = None
    StealthyFetcher = None
    log.error(f"\u274C Gagal import scrapling.fetchers: {e}")

# Ambang minimal karakter agar konten dianggap valid (di bawah ini -> coba stealth)
MIN_CONTENT_LEN = 200


def _extract_text(page, url: str) -> str:
    """Ekstrak teks bersih dari objek Selector, tahan banting terhadap perubahan API."""
    if page is None:
        return ""

    parsed = urllib.parse.urlparse(url)

    # 1) GitHub: parser README spesifik
    if "github.com" in parsed.netloc:
        try:
            els = page.css(".markdown-body *::text").getall()
            txt = "\n".join(t.strip() for t in els if t and t.strip())
            if txt.strip():
                log.info("\u2139\uFE0F Terdeteksi GitHub, memakai parser README spesifik.")
                return txt
        except Exception as e:  # noqa: BLE001
            log.warning(f"\u26A0\uFE0F Parser GitHub gagal: {e}")

    # 2) Umum: get_all_text() -> di API baru mengembalikan SATU TextHandler (string)
    try:
        all_text = page.get_all_text(
            ignore_tags=("script", "style", "nav", "footer", "header")
        )
        text = str(all_text)
        paras = [ln.strip() for ln in text.split("\n") if len(ln.strip()) > 20]
        if paras:
            return "\n\n".join(paras)
        if text.strip():
            return text.strip()
    except Exception as e:  # noqa: BLE001
        log.warning(f"\u26A0\uFE0F get_all_text gagal: {e}")

    # 3) Fallback terakhir: ambil teks dari <article>/<p>
    try:
        parts = page.css("article ::text").getall() + page.css("p::text").getall()
        paras = [t.strip() for t in parts if t and len(t.strip()) > 20]
        if paras:
            return "\n\n".join(paras)
    except Exception as e:  # noqa: BLE001
        log.warning(f"\u26A0\uFE0F Fallback css text gagal: {e}")

    return ""


def _fetch_fast(url: str):
    """Layer 1: HTTP cepat (cocok untuk situs tanpa anti-bot, mis. GitHub)."""
    if Fetcher is None:
        return None
    try:
        return Fetcher.get(url, stealthy_headers=True)
    except TypeError:
        # Versi lama mungkin tak punya argumen stealthy_headers
        try:
            return Fetcher.get(url)
        except Exception as e:  # noqa: BLE001
            log.warning(f"\u26A0\uFE0F Fetcher.get gagal: {e}")
            return None
    except Exception as e:  # noqa: BLE001
        log.warning(f"\u26A0\uFE0F Fetcher.get gagal: {e}")
        return None


def _fetch_stealth(url: str):
    """Layer 2: browser stealth (Camoufox) untuk menembus Cloudflare/WAF."""
    if StealthyFetcher is None:
        return None
    try:
        return StealthyFetcher.fetch(
            url,
            headless=True,
            network_idle=True,
            solve_cloudflare=True,
            timeout=60000,  # >=60s direkomendasikan saat solve Cloudflare
        )
    except Exception as e:  # noqa: BLE001
        log.error(
            f"\u274C StealthyFetcher gagal: {e}. "
            "Pastikan browser stealth sudah terpasang: jalankan `scrapling install`."
        )
        return None


def scrape_data(target_urls: str):
    url_list = [u.strip() for u in target_urls.split(",") if u.strip()]
    combined_clean_text = ""
    url_references = ""

    log.info(f"\U0001F517 [SCRAPE] Memproses {len(url_list)} sumber...")

    if Fetcher is None and StealthyFetcher is None:
        raise RuntimeError(
            "scrapling.fetchers tidak bisa diimport. Jalankan: "
            "pip install -r requirements.txt && scrapling install"
        )

    for i, url in enumerate(url_list):
        idx = i + 1
        try:
            # Layer 1: HTTP cepat
            page = _fetch_fast(url)
            clean_text = _extract_text(page, url)

            # Layer 2: kalau hasil tipis/kosong (kemungkinan diblokir), pakai stealth
            if len(clean_text.strip()) < MIN_CONTENT_LEN:
                log.info(
                    f"\U0001F6E1\uFE0F Konten tipis ({len(clean_text.strip())} char) di {url}. "
                    "Beralih ke StealthyFetcher (anti Cloudflare)..."
                )
                page = _fetch_stealth(url)
                stealth_text = _extract_text(page, url)
                if len(stealth_text.strip()) > len(clean_text.strip()):
                    clean_text = stealth_text

            if clean_text and len(clean_text.strip()) >= 20:
                combined_clean_text += f"\n\n--- REF {idx} ---\n{clean_text}"
                url_references += f"- {url}\n"
                log.info(
                    f"\u2705 Scrape {idx} sukses ({len(clean_text)} karakter): {url}"
                )
            else:
                log.warning(
                    f"\u274C Scrape {idx} gagal: konten kosong/terblokir. URL: {url}"
                )

        except Exception as e:  # noqa: BLE001
            log.error(f"\u274C Scrape {idx} gagal fatal: {e} | URL: {url}")

    if not combined_clean_text:
        raise ValueError(
            f"Semua target scraping gagal ({len(url_list)} URL). "
            "Kemungkinan: situs diblokir anti-bot (butuh `scrapling install` untuk StealthyFetcher), "
            "URL tidak valid, atau tidak ada koneksi internet."
        )

    return combined_clean_text, url_references
