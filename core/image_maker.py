import os
import httpx
import random
import base64
from io import BytesIO
from PIL import Image, ImageDraw, ImageFont, ImageFilter

from core.logger import get_logger

log = get_logger()

def get_pexels_image(query):
    """Cari stok foto dari Pexels"""
    api_key = os.getenv("PEXELS_KEY")
    if not api_key:
        return None
    
    try:
        url = f"https://api.pexels.com/v1/search?query={query}&per_page=1"
        headers = {"Authorization": api_key}
        with httpx.Client() as client:
            res = client.get(url, headers=headers, timeout=15)
            data = res.json()
            if data.get("photos"):
                raw_url = data["photos"][0]["src"]["original"]
                # Minta ukuran spesifik 1400x700
                img_url = f"{raw_url}?auto=compress&cs=tinysrgb&w=1400&h=700&fit=crop"
                img_res = client.get(img_url)
                return Image.open(BytesIO(img_res.content))
    except Exception as e:
        log.info(f"   ⚠️ Pexels Error: {e}")
    return None

def generate_flux_image(prompt):
    """Generate gambar via Pollinations AI (Flux Model)"""
    seed = random.randint(0, 99999)
    url = f"https://image.pollinations.ai/prompt/{prompt}?width=1400&height=700&seed={seed}&model=flux-schnell&nologo=true"
    try:
        with httpx.Client() as client:
            res = client.get(url, timeout=30)
            return Image.open(BytesIO(res.content))
    except Exception as e:
        log.info(f"   ⚠️ AI Image Error: {e}")
    return None

def add_text_overlay(img, title_text):
    """Nempelin gradasi dan teks judul dengan margin aman (Padding)"""
    width, height = img.size
    overlay = Image.new('RGBA', img.size, (0, 0, 0, 0))
    draw = ImageDraw.Draw(overlay)

    # ==========================================
    # 1. SETUP MARGIN (SAFE ZONE)
    # ==========================================
    # Kasih margin sekitar 8% dari lebar gambar (untuk 1400px ini sekitar 112px)
    margin_x = max(100, int(width * 0.08)) 
    max_text_width = width - (margin_x * 2) # Lebar maksimal teks setelah dipotong margin kiri-kanan

    # 2. Buat Gradasi Gelap (Sedikit lebih lebar agar teks tetap kontras)
    for x in range(int(width * 0.75)):
        alpha = int(230 * (1 - x / (width * 0.75)))
        draw.line([(x, 0), (x, height)], fill=(0, 0, 0, alpha))

    # 3. Setup Font
    try:
        font_path = "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"
        if not os.path.exists(font_path):
             font_path = "arial.ttf"
        
        font_size = 65 if len(title_text) > 50 else 75
        font = ImageFont.truetype(font_path, font_size)
    except:
        font = ImageFont.load_default()

    # 4. Branding "kodeabc." (Ikut margin_x)
    draw.text((margin_x, 70), "kodeabc.", fill=(255, 255, 255, 255))
    draw.line([(margin_x, 105), (margin_x + 60, 105)], fill=(255, 255, 255, 150), width=3)

    # 5. Wrap Title Text (Berdasarkan max_text_width yang baru)
    words = title_text.split()
    lines = []
    current_line = ""
    for word in words:
        test_line = f"{current_line} {word}".strip()
        bbox = draw.textbbox((0, 0), test_line, font=font)
        # Cek apakah lebar teks melebihi max_text_width
        if bbox[2] < max_text_width:
            current_line = test_line
        else:
            lines.append(current_line)
            current_line = word
    lines.append(current_line)

    # 6. Gambar Teks (Posisi X sekarang dinamis menggunakan margin_x)
    line_height = font.getbbox("Ay")[3] + 20
    total_h = len(lines) * line_height
    start_y = (height // 2) - (total_h // 2) + 40

    for i, line in enumerate(lines):
        draw.text((margin_x, start_y + (i * line_height)), line, fill=(255, 255, 255, 255), font=font)

    combined = Image.alpha_composite(img.convert('RGBA'), overlay)
    return combined.convert('RGB')

def generate_thumbnail(title, keyword):
    """Fungsi Utama Image Maker"""
    log.info(f"   🔍 Mencari visual untuk keyword: {keyword}")
    
    # Layer 1: Pexels
    img = get_pexels_image(keyword)
    
    # Layer 2: Fallback AI
    if not img:
        log.info("   🎨 Pexels kosong, membuat gambar via AI...")
        prompt = f"Minimalist technology concept, {keyword}, sleek modern aesthetic, 8k, no text"
        img = generate_flux_image(prompt)
    
    # Layer 3: Solid Color (Final Fallback)
    if not img:
        log.info("   ⬜ Menggunakan background solid.")
        img = Image.new('RGB', (1400, 700), color=(30, 30, 30))

    # Tambahkan Teks
    final_img = add_text_overlay(img, title)
    
    # Convert ke Base64 (untuk di-POST ke API)
    buffered = BytesIO()
    final_img.save(buffered, format="JPEG", quality=90)
    img_str = base64.b64encode(buffered.getvalue()).decode()
    
    return f"data:image/jpeg;base64,{img_str}"