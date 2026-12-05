"""
Icon Generator for Faah Autonomous (FAAH-AUTOMATA)
Generates high-resolution PNG, ICO, and ICNS icons, plus SVG.
"""

import os
import math
import subprocess
from PIL import Image, ImageDraw, ImageFilter

def create_master_icon(size=1024):
    # Create image with transparent background
    img = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    draw = ImageDraw.Draw(img)

    # 1. Outer Squircle / Rounded Rectangle
    pad = int(size * 0.05)
    r = int(size * 0.22)
    x0, y0, x1, y1 = pad, pad, size - pad, size - pad

    # Draw gradient background
    bg = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    bg_draw = ImageDraw.Draw(bg)

    # Base dark gradient
    for y in range(y0, y1):
        progress = (y - y0) / (y1 - y0)
        # Deep space gradient from #0d1322 to #05070d
        r_c = int(13 * (1 - progress) + 5 * progress)
        g_c = int(19 * (1 - progress) + 7 * progress)
        b_c = int(34 * (1 - progress) + 14 * progress)
        bg_draw.line([(x0, y), (x1, y)], fill=(r_c, g_c, b_c, 255))

    # Mask for squircle
    mask = Image.new("L", (size, size), 0)
    mask_draw = ImageDraw.Draw(mask)
    mask_draw.rounded_rectangle([x0, y0, x1, y1], radius=r, fill=255)

    img.paste(bg, (0, 0), mask)

    # 2. Subtle Border Glow (Cyan to Emerald)
    border_draw = ImageDraw.Draw(img)
    border_draw.rounded_rectangle([x0, y0, x1, y1], radius=r, outline=(16, 185, 129, 90), width=int(size * 0.012))
    border_draw.rounded_rectangle([x0 + 4, y0 + 4, x1 - 4, y1 - 4], radius=r - 4, outline=(6, 182, 212, 45), width=2)

    # 3. Ambient Glow layer behind emblem
    glow = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    glow_draw = ImageDraw.Draw(glow)
    cx, cy = size // 2, size // 2

    glow_r = int(size * 0.32)
    glow_draw.ellipse([cx - glow_r, cy - glow_r, cx + glow_r, cy + glow_r], fill=(16, 185, 129, 65))
    glow_r2 = int(size * 0.20)
    glow_draw.ellipse([cx - glow_r2, cy - glow_r2, cx + glow_r2, cy + glow_r2], fill=(6, 182, 212, 90))
    glow = glow.filter(ImageFilter.GaussianBlur(radius=int(size * 0.08)))
    img = Image.alpha_composite(img, glow)

    # 4. Keyboard Keycap Contour (3D Floating Keycap)
    key_pad = int(size * 0.18)
    kx0, ky0, kx1, ky1 = key_pad, key_pad + int(size * 0.02), size - key_pad, size - key_pad + int(size * 0.02)
    kr = int(size * 0.12)

    key_overlay = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    kd = ImageDraw.Draw(key_overlay)
    # Bevel bottom shadow
    kd.rounded_rectangle([kx0, ky0 + int(size * 0.02), kx1, ky1 + int(size * 0.02)], radius=kr, fill=(10, 15, 28, 180))
    # Key top surface
    kd.rounded_rectangle([kx0, ky0, kx1, ky1], radius=kr, fill=(20, 29, 48, 220), outline=(56, 189, 248, 80), width=int(size * 0.008))
    img = Image.alpha_composite(img, key_overlay)

    # 5. Electric Lightning & Cyber Typing Speed Symbol
    bolt_overlay = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    bd = ImageDraw.Draw(bolt_overlay)

    # Lightning Polygon coordinates relative to center
    # Dynamic angular bolt
    scale = size / 1024
    bolt_pts = [
        (cx + 40 * scale, cy - 250 * scale),
        (cx - 130 * scale, cy - 20 * scale),
        (cx - 15 * scale, cy - 10 * scale),
        (cx - 65 * scale, cy + 260 * scale),
        (cx + 145 * scale, cy + 10 * scale),
        (cx + 25 * scale, cy - 5 * scale),
    ]

    # Draw neon outer glow for bolt
    for spread in range(12, 1, -2):
        alpha = int(120 / (spread / 2))
        bd.polygon(bolt_pts, fill=(16, 185, 129, alpha))
    bolt_overlay = bolt_overlay.filter(ImageFilter.GaussianBlur(radius=int(size * 0.02)))

    # Sharp bright lightning bolt with gradient effect
    sharp_bolt = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    sbd = ImageDraw.Draw(sharp_bolt)
    sbd.polygon(bolt_pts, fill=(240, 253, 250, 255)) # Pure brilliant cyan-white core

    # Inner gradient/accent
    inner_pts = [
        (cx + 30 * scale, cy - 220 * scale),
        (cx - 110 * scale, cy - 20 * scale),
        (cx - 10 * scale, cy - 10 * scale),
        (cx - 50 * scale, cy + 220 * scale),
        (cx + 120 * scale, cy + 10 * scale),
        (cx + 20 * scale, cy - 5 * scale),
    ]
    sbd.polygon(inner_pts, fill=(52, 211, 153, 240)) # Emerald green core

    # Center beam
    core_pts = [
        (cx + 20 * scale, cy - 180 * scale),
        (cx - 80 * scale, cy - 20 * scale),
        (cx - 5 * scale, cy - 10 * scale),
        (cx - 35 * scale, cy + 180 * scale),
        (cx + 90 * scale, cy + 10 * scale),
        (cx + 15 * scale, cy - 5 * scale),
    ]
    sbd.polygon(core_pts, fill=(255, 255, 255, 255)) # Pure white central streak

    # Typing speed dots / autonomous telemetry waves on the right
    dots = [
        (cx + 190 * scale, cy - 140 * scale, 16 * scale),
        (cx + 220 * scale, cy - 40 * scale, 22 * scale),
        (cx + 200 * scale, cy + 60 * scale, 18 * scale),
        (cx + 160 * scale, cy + 150 * scale, 12 * scale),
    ]
    for dx, dy, dr in dots:
        sbd.ellipse([dx - dr, dy - dr, dx + dr, dy + dr], fill=(56, 189, 248, 220))

    img = Image.alpha_composite(img, bolt_overlay)
    img = Image.alpha_composite(img, sharp_bolt)

    return img

def export_all():
    assets_dir = "/Users/faheelbhat/key/Faah Autonomous/assets"
    os.makedirs(assets_dir, exist_ok=True)

    print("Generating 1024x1024 master icon...")
    master = create_master_icon(1024)
    master_path = os.path.join(assets_dir, "icon_1024.png")
    master.save(master_path, "PNG")

    # Save standard icon.png (512x512)
    icon_512 = master.resize((512, 512), Image.Resampling.LANCZOS)
    icon_512.save(os.path.join(assets_dir, "icon.png"), "PNG")

    # Save favicon.png (64x64) and apple-touch-icon (180x180)
    icon_64 = master.resize((64, 64), Image.Resampling.LANCZOS)
    icon_64.save(os.path.join(assets_dir, "favicon.png"), "PNG")
    
    icon_180 = master.resize((180, 180), Image.Resampling.LANCZOS)
    icon_180.save(os.path.join(assets_dir, "apple-touch-icon.png"), "PNG")

    # Generate Windows .ico
    print("Generating Windows .ico...")
    ico_sizes = [(16, 16), (32, 32), (48, 48), (64, 64), (128, 128), (256, 256)]
    master.save(os.path.join(assets_dir, "icon.ico"), format="ICO", sizes=ico_sizes)

    # Generate macOS .icns using iconutil if available
    print("Generating macOS .icns...")
    iconset_dir = os.path.join(assets_dir, "icon.iconset")
    os.makedirs(iconset_dir, exist_ok=True)

    icon_specs = [
        (16, "icon_16x16.png"),
        (32, "icon_16x16@2x.png"),
        (32, "icon_32x32.png"),
        (64, "icon_32x32@2x.png"),
        (128, "icon_128x128.png"),
        (256, "icon_128x128@2x.png"),
        (256, "icon_256x256.png"),
        (512, "icon_256x256@2x.png"),
        (512, "icon_512x512.png"),
        (1024, "icon_512x512@2x.png"),
    ]

    for px, filename in icon_specs:
        resized = master.resize((px, px), Image.Resampling.LANCZOS)
        resized.save(os.path.join(iconset_dir, filename))

    try:
        icns_path = os.path.join(assets_dir, "icon.icns")
        subprocess.run(["iconutil", "-c", "icns", iconset_dir, "-o", icns_path], check=True)
        print("Successfully created icon.icns via iconutil!")
    except Exception as e:
        print(f"Could not build .icns via iconutil: {e}")
    finally:
        # Clean up iconset temp folder
        import shutil
        shutil.rmtree(iconset_dir, ignore_errors=True)

    # Generate clean SVG version
    svg_content = '''<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 512 512" width="100%" height="100%">
  <defs>
    <linearGradient id="bgGrad" x1="0%" y1="0%" x2="100%" y2="100%">
      <stop offset="0%" stop-color="#0f172a"/>
      <stop offset="100%" stop-color="#020617"/>
    </linearGradient>
    <linearGradient id="boltGrad" x1="0%" y1="0%" x2="100%" y2="100%">
      <stop offset="0%" stop-color="#a7f3d0"/>
      <stop offset="50%" stop-color="#34d399"/>
      <stop offset="100%" stop-color="#06b6d4"/>
    </linearGradient>
    <filter id="neonGlow" x="-20%" y="-20%" width="140%" height="140%">
      <feGaussianBlur stdDeviation="16" result="blur"/>
      <feMerge>
        <feMergeNode in="blur"/>
        <feMergeNode in="SourceGraphic"/>
      </feMerge>
    </filter>
  </defs>
  <rect x="24" y="24" width="464" height="464" rx="104" fill="url(#bgGrad)" stroke="#10b981" stroke-width="4" stroke-opacity="0.35"/>
  <rect x="88" y="98" width="336" height="326" rx="60" fill="#1e293b" fill-opacity="0.65" stroke="#38bdf8" stroke-width="2.5" stroke-opacity="0.4"/>
  <path d="M 276 80 L 190 245 L 248 250 L 220 432 L 325 260 L 268 255 Z" fill="url(#boltGrad)" filter="url(#neonGlow)"/>
  <circle cx="355" cy="190" r="10" fill="#38bdf8" opacity="0.8"/>
  <circle cx="370" cy="240" r="14" fill="#10b981" opacity="0.9"/>
  <circle cx="358" cy="295" r="11" fill="#38bdf8" opacity="0.75"/>
</svg>'''
    with open(os.path.join(assets_dir, "icon.svg"), "w") as f:
        f.write(svg_content)
    print("Saved icon.svg!")

if __name__ == "__main__":
    export_all()
    print("All icons successfully generated in assets/")
