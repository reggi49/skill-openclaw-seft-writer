import os
import httpx

from core.logger import get_logger

log = get_logger()


class PublishError(Exception):
    """Error khusus tahap publish supaya main.py tahu persis letak & sebab kegagalan."""

    def __init__(self, message, status_code=None, body=None):
        super().__init__(message)
        self.status_code = status_code
        self.body = body


CATEGORY_MAP = {
    "programming": "635692a2dbac7bb9ad31f00d",
    "technology": "635693c8dbac7bb9ad31f00e",
    "internet of things": "6387239b2b0055b07adc11ec",
    "iot": "6387239b2b0055b07adc11ec",
    "video": "63a1841a2df5e4a9c714422b",
}


def _resolve_category(category: str) -> str:
    raw = (category or "").lower().strip()
    # Jika sudah berupa ObjectId Mongo (24 hex), pakai langsung
    if len(raw) == 24 and all(c in "0123456789abcdef" for c in raw):
        return raw
    return CATEGORY_MAP.get(raw, "635693c8dbac7bb9ad31f00e")  # default: technology


def publish_article(ai_data, category, image_base64):
    """Kirim artikel final ke API kodeabc.

    Mengembalikan dict {success, status_code, article_id, raw} bila sukses.
    Melempar PublishError bila gagal -> sehingga status TIDAK pernah palsu.
    """
    API_ENDPOINT = os.getenv("API_ENDPOINT")
    SECRET_KEY = os.getenv("SECRET_KEY")

    # 1. Validasi konfigurasi SEBELUM kirim (penyebab umum gagal senyap)
    if not API_ENDPOINT:
        raise PublishError("API_ENDPOINT tidak diset di .env")
    if not SECRET_KEY:
        raise PublishError("SECRET_KEY tidak diset di .env")

    payload = {
        "title": ai_data["title"],
        "description": ai_data["meta_desc"],
        "content": ai_data["content"],
        "categoryId": _resolve_category(category),
        "userId": "635def0b6094eb6d770dc213",  # ID User lu
        "imageBase64": image_base64,
        "tags": ai_data["tags"],
    }
    headers = {
        "Authorization": f"Bearer {SECRET_KEY}",
        "Content-Type": "application/json",
    }

    log.info("\U0001F4E4 [PUBLISH] Mengirim artikel ke portal...")

    # 2. Kirim request (bedakan timeout vs koneksi vs error lain)
    try:
        with httpx.Client() as client:
            res = client.post(API_ENDPOINT, json=payload, headers=headers, timeout=60.0)
    except httpx.TimeoutException as e:
        raise PublishError(f"Timeout (>60s) saat menghubungi API: {e}")
    except httpx.RequestError as e:
        # DNS gagal, connection refused, SSL, dll
        raise PublishError(f"Gagal koneksi ke API ({API_ENDPOINT}): {e}")

    # 3. Cek status HTTP -> tampilkan body asli dari server biar tahu alasan ditolak
    if res.status_code >= 400:
        raise PublishError(
            f"API menolak request (HTTP {res.status_code})",
            status_code=res.status_code,
            body=res.text[:500],
        )

    # 4. Pastikan response valid JSON
    try:
        result = res.json()
    except Exception:
        raise PublishError(
            "Response API bukan JSON yang valid",
            status_code=res.status_code,
            body=res.text[:500],
        )

    # 5. Cek flag success dari API (kasus 'sukses palsu' -> artikel tidak tersimpan)
    if not result.get("success"):
        raise PublishError(
            "API merespon tapi success=false (artikel TIDAK tersimpan di portal)",
            status_code=res.status_code,
            body=str(result)[:500],
        )

    # 6. Sukses beneran
    data = result.get("data")
    article_id = data.get("_id") if isinstance(data, dict) else result.get("id")
    return {
        "success": True,
        "status_code": res.status_code,
        "article_id": article_id,
        "raw": result,
    }
