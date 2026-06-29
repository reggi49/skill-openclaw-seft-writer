---
name: writer-kodeabc
description: Agen penulis blog teknologi otomatis. Scrape browser stealth, failover Gemini/Ollama, thumbnail Pillow, dan auto-publish API.
license: MIT
metadata:
  author: Muhamad Reggi
  version: 3.2.0
---

# Writer KodeABC v3 (Python)

Sistem blogging otomatis berbasis sumber nyata (grounded) yang mampu menembus Cloudflare dan menghasilkan artikel SEO-friendly dengan visual branding otomatis.

---

# Setup Cepat

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
patchright install
```

**Environment Path:** `/root/.openclaw/.env`

---

# Protokol Eksekusi (Anti-RTO & Traceable)

> PENTING: Asisten WAJIB menjalankan command di background untuk menghindari Request Timeout (RTO).

Gunakan protokol berikut:

```bash
source .venv/bin/activate

nohup python3 main.py \
  --topic "Topik" \
  --category "tech" \
  --targetUrls "URL1,URL2" \
  > /dev/null 2>&1 &

sleep 2 && tail -n 5 logs/writer-kodeabc.log
```

## Kewajiban Asisten

- Gunakan `nohup` dan `&` agar proses berjalan di background.
- Tampilkan 5 baris terakhir dari `logs/writer-kodeabc.log` segera setelah eksekusi sebagai bukti proses dimulai (PID).
- Informasikan kepada user bahwa proses sedang berjalan dan biarkan sistem selesai secara mandiri.

---

# Arsitektur Utama

## 1. Stealth Scraper

Melewati Cloudflare/WAF menggunakan `StealthySession`.

Memiliki dual-layer extraction:

- Readability
- CSS Fallback

---

## 2. LLM Failover

### Primary
- `gemini-2.5-flash`

### Fallback
- `gemini-2.5-flash-lite`
- Aktif jika terjadi `429` atau `503`

### Emergency
- Ollama lokal:
  - `qwen3.5:9b`

---

# 3. Image Engine

Membuat thumbnail `1400x700` dengan **Safe Margin 8%**.

Teks tidak akan menempel ke pinggir layar (**anti-clipping**).

---

# Troubleshooting & Logging

Setiap aktivitas dicatat secara detail dan terstruktur.

## Log Path

```text
logs/writer-kodeabc.log     # log aktivitas (rotasi harian, auto-hapus >7 hari)
logs/last_run.json          # status terstruktur run terakhir (dibaca openclaw)
```

## Cara Baca Hasil (Sukses / Gagal)

Proses sekarang melaporkan hasil secara pasti, TIDAK lagi "sukses palsu":

1. **Exit code**: `0` = sukses, `1` = gagal. openclaw bisa langsung pakai ini.
2. **Baris RESULT** di akhir log:
   - `RESULT: SUCCESS | title=... | id=...`
   - `RESULT: FAILED | stage=publish | reason=...`
3. **last_run.json**, contoh saat gagal:
   ```json
   { "success": false, "stage": "publish", "http_status": 500,
     "error": "API menolak request (HTTP 500)" }
   ```

Cek cepat dari openclaw:

```bash
cat logs/last_run.json | jq '.success, .stage, .error'
grep "RESULT:" logs/writer-kodeabc.log | tail -n 1
```

## Tracing Kegagalan Publish

Field `stage` menunjukkan tahap persis kegagalan (`scrape`, `ai`, `image`, `publish`).
Khusus publish, log mencatat **HTTP status + body asli dari server**, termasuk kasus
`success=false` (artikel ditolak / duplikat) yang dulu lolos sebagai sukses.

## Manajemen Log

Log otomatis dirotasi tiap tengah malam dan file lebih tua dari **7 hari** dihapus
otomatis saat proses dijalankan (lihat `core/logger.py` -> `cleanup_old_logs`).

## Common Error

Jika muncul:

```text
ModuleNotFoundError
```

Pastikan menjalankan:

```bash
source .venv/bin/activate
```

sebelum memanggil:

```bash
python3
```

---

# Aturan Konten (SEO)

## Grounded
Fakta wajib berasal dari URL referensi.

## No Cliché
Larangan kata seperti:

- "Di era digital"
- "Revolusioner"
- dan cliché AI lainnya

## Humanized
Gunakan tone:
- tech enthusiast
- santai
- gaya Discord/community

---

# Perubahan v3.2.0

## 1. Detail Setup Disederhanakan
Setup diringkas agar fokus pada bagian teknis yang benar-benar penting.

## 2. Protokol Background Execution Ditambahkan
Asisten sekarang diwajibkan:

- menjalankan proses menggunakan `nohup`
- menggunakan background process (`&`)
- menampilkan `tail log`

Tujuan:
- mencegah halusinasi status proses
- menghindari Request Timeout (RTO)
- membuat workflow lebih traceable