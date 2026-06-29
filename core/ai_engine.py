import os
import re
import time
import httpx
import google.generativeai as genai

from core.logger import get_logger

log = get_logger()

def generate_content(topic: str, combined_clean_text: str, url_references: str):
    """
    Memproses teks mentah menjadi artikel blog menggunakan Gemini API
    dengan fallback ke Ollama lokal.
    """
    GEMINI_API_KEY = os.getenv("GEMINI_API_KEY")
    OLLAMA_URL = os.getenv("OLLAMA_URL")
    
    if not GEMINI_API_KEY:
        raise ValueError("GEMINI_API_KEY tidak ditemukan di file .env")

    genai.configure(api_key=GEMINI_API_KEY)
    
    # Prompt persis seperti versi Node.js lu
    text_prompt = f"""Bertindaklah sebagai tech-blogger profesional. Tugas Anda adalah menulis artikel blog mendalam berdasarkan referensi yang diberikan.

    REFERENSI:
    {combined_clean_text}

    TOPIK UTAMA (KEYWORD): {topic}

    ========================
    MODE ANTI-HALUSINASI KETAT
    ========================
    Kamu WAJIB mengikuti langkah ini secara berurutan dalam pikiranmu sebelum menulis:
    1 — EKSTRAK: Ambil SEMUA fakta penting HANYA dari referensi tertulis.
    2 — VALIDASI: Pastikan tidak ada fakta dari luar teks, asumsi, atau angka karangan.
    3 — PENULISAN: Gunakan HANYA daftar fakta tervalidasi. 
    4 — DILARANG menggunakan em-dash (—). Gunakan tanda koma atau titik.
    5 — DILARANG menggunakan kata-kata AI yang "lebay" seperti: "cerdas", "memukau", "revolusioner", "solusi cerdas", "tidak diragukan lagi".
    6 — STORYTELLING: Gunakan kalimat aktif. Bayangkan Anda sedang menjelaskan tutorial ini kepada teman sesama gamer di Discord, bukan menulis jurnal ilmiah.
    7 — VARIASI: Campur kalimat pendek dan panjang agar tidak monoton.
   
    ========================
    ATURAN GAYA (HUMAN NATURAL)
    ========================
    - Gaya bahasa: tech blog Indonesia (seperti Kompas Tekno / Tech in Asia).
    - Variasikan panjang kalimat (kombinasi kalimat pendek dan panjang agar mengalir).
    - Hindari klise AI: DILARANG KERAS menggunakan frasa "Di era digital ini", "Tidak dapat dipungkiri", atau "Kesimpulannya".
    - Gunakan transisi paragraf yang natural, bukan template robot.

    ========================
    ATURAN SEO & STRUKTUR KONTEN
    ========================
    - Gunakan struktur Markdown (##, ###) untuk subjudul.
    - Gunakan **bold** HANYA untuk istilah penting di dalam konten.
    - Keyword "{topic}" WAJIB muncul secara natural di paragraf pertama.
    - TABEL: Jika terdapat data teknis, perbandingan, atau spek, WAJIB sajikan dalam Markdown Table.
    - KODE: Gunakan Markdown Code Fences (```bash atau 
```jsx). DILARANG keras menggunakan tag HTML <pre> atau <code>.
    - DILARANG menyertakan kutipan inline seperti [REF 1]. Rangkum data menjadi kalimat utuh.
    - Di akhir CONTENT, buat "## Referensi" dan cantumkan link ini:
    {url_references}

    ========================
    FORMAT OUTPUT MUTLAK (SYSTEM RULES)
    ========================
    1. JANGAN gunakan bintang/bold (**) pada baris TITLE, META_DESC, TAGS, dan IMAGE_PROMPT.
    2. META_DESC WAJIB berupa teks murni (plain text), 1-2 kalimat UTUH yang SELESAI.

    Keluarkan output dengan format persis seperti ini:
    TITLE: [Judul Artikel]
    THUMB_TITLE: [Judul Gambar Sangat Singkat, Maks 40 Karakter]
    META_DESC: [Deskripsi SEO utuh]
    TAGS: [Tag1, Tag2]
    IMAGE_PROMPT: [Deskripsi visual spesifik dalam bahasa Inggris]
    IMAGE_KEYWORD: [Ekstrak 1-3 kata kunci benda utama dalam bahasa Inggris]
    CONTENT: [Isi artikel Markdown sesuai semua aturan di atas]"""

    ai_response_text = ""
    
    try:
        log.info("   🚀 Layer 1: Mencoba gemini-2.5-flash...")
        model = genai.GenerativeModel('gemini-2.5-flash')
        response = model.generate_content(text_prompt)
        ai_response_text = response.text
        log.info("   ✅ Layer 1 Sukses: Gemini 2.5 Flash berhasil merangkum.")
        
    except Exception as e:
        log.info(f"   ⚠️ Layer 1 Gagal: {str(e)}. Menunggu 5 detik beralih ke Lite...")
        time.sleep(5)
        
        try:
            log.info("   🔄 Layer 2: Mencoba gemini-2.5-flash-lite...")
            model_lite = genai.GenerativeModel('gemini-2.5-flash-lite')
            response_lite = model_lite.generate_content(text_prompt)
            ai_response_text = response_lite.text
            log.info("   ✅ Layer 2 Sukses: Gemini Lite berhasil merangkum.")
            
        except Exception as lite_error:
            log.info(f"   ⚠️ Layer 2 Gagal. Beralih ke Layer 3: Local Ollama (qwen3.5:9b)...")
            try:
                # Menggunakan httpx (pengganti axios) untuk nembak Ollama lokal
                ollama_payload = {
                    "model": "qwen3.5:9b",
                    "prompt": text_prompt,
                    "stream": False,
                    "options": {"num_ctx": 8192, "temperature": 0.7}
                }
                res = httpx.post(OLLAMA_URL or "http://localhost:11434/api/generate", json=ollama_payload, timeout=300.0)
                res.raise_for_status()
                ai_response_text = res.json().get("response", "")
                log.info("   ✅ Layer 3 Sukses: Ollama menyelesaikan tugas.")
            except Exception as ollama_err:
                raise RuntimeError(f"Semua layer AI gagal. Ollama: {str(ollama_err)}")

    # ==========================================
    # PARSING DATA AI & SANITASI KODE
    # ==========================================
    # Ekstraksi menggunakan Regex (Regex di Python sangat mirip dengan JS)
    title_match = re.search(r'TITLE:\s*(.*)', ai_response_text, re.IGNORECASE)
    title = title_match.group(1).replace('*', '').replace('"', '').replace('#', '').strip() if title_match else topic

    thumb_match = re.search(r'THUMB_TITLE:\s*(.*)', ai_response_text, re.IGNORECASE)
    thumb_title = thumb_match.group(1).strip() if thumb_match else title

    meta_match = re.search(r'META_DESC:\s*(.*)', ai_response_text, re.IGNORECASE)
    meta_desc = meta_match.group(1).replace('*', '').replace('"', '').replace('#', '').strip() if meta_match else ""

    tags_match = re.search(r'TAGS:\s*(.*)', ai_response_text, re.IGNORECASE)
    tags = tags_match.group(1).replace('*', '').strip() if tags_match else "AI, Tech"

    visual_match = re.search(r'IMAGE_PROMPT:\s*(.*)', ai_response_text, re.IGNORECASE)
    visual_prompt = visual_match.group(1).strip() if visual_match else topic

    keyword_match = re.search(r'IMAGE_KEYWORD:\s*(.*)', ai_response_text, re.IGNORECASE)
    image_keyword = keyword_match.group(1).strip() if keyword_match else "technology device"

    content_match = re.search(r'CONTENT:([\s\S]*)', ai_response_text, re.IGNORECASE)
    content = content_match.group(1).strip() if content_match else ai_response_text

    # Bersihkan konten (em-dash, tag kotor)
    content = content.replace('—', ', ')
    content = re.sub(r'\[REF\s*\d+\]', '', content, flags=re.IGNORECASE)
    content = re.sub(r'<pre>|</pre>|<code>|</code>', '', content, flags=re.IGNORECASE)

    return {
        "title": title,
        "thumb_title": thumb_title,
        "meta_desc": meta_desc,
        "tags": tags,
        "image_prompt": visual_prompt,
        "image_keyword": image_keyword,
        "content": content
    }