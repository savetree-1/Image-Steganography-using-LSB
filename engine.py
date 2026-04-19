"""
Covert — Steganography Engine
Core logic: LSB image/audio stego, AES-256-GCM, QR, heatmap, reports.
Author: Ankush Rawat
"""

import os
import wave
import hashlib
import secrets
from datetime import datetime
from typing import Tuple, Optional
from PIL import Image, ImageDraw

# ── Optional dependency detection ─────────────────────────────────────────────
try:
    from cryptography.hazmat.primitives.ciphers.aead import AESGCM
    HAS_CRYPTO = True
except ImportError:
    HAS_CRYPTO = False

try:
    import qrcode
    HAS_QR = True
except ImportError:
    HAS_QR = False

try:
    from reportlab.lib.pagesizes import A4
    from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle
    from reportlab.lib.styles import ParagraphStyle
    from reportlab.lib.colors import HexColor
    from reportlab.lib.units import cm
    HAS_PDF = True
except ImportError:
    HAS_PDF = False

# Marker prefix embedded in message to flag AES-encrypted payloads
ENC_MARKER = "COVERT_ENC:"


# ──────────────────────────────────────────────────────────────────────────────
# AES-256-GCM Encryption
# ──────────────────────────────────────────────────────────────────────────────
class AESCrypto:
    """AES-256-GCM authenticated encryption / decryption."""

    @staticmethod
    def _key(pw: str) -> bytes:
        return hashlib.sha256(pw.encode()).digest()

    @staticmethod
    def encrypt(plaintext: str, pw: str) -> str:
        """Return hex-encoded nonce‖ciphertext string."""
        if not HAS_CRYPTO:
            raise ImportError("Run: pip install cryptography")
        nonce = secrets.token_bytes(12)
        ct = AESGCM(AESCrypto._key(pw)).encrypt(nonce, plaintext.encode("utf-8"), None)
        return (nonce + ct).hex()

    @staticmethod
    def decrypt(hex_data: str, pw: str) -> str:
        if not HAS_CRYPTO:
            raise ImportError("Run: pip install cryptography")
        raw = bytes.fromhex(hex_data)
        pt = AESGCM(AESCrypto._key(pw)).decrypt(raw[:12], raw[12:], None)
        return pt.decode("utf-8")


# ──────────────────────────────────────────────────────────────────────────────
# Image Steganography (LSB)
# ──────────────────────────────────────────────────────────────────────────────
class ImageStego:
    """LSB (Least Significant Bit) steganography for PNG/JPEG images."""

    @staticmethod
    def capacity(image: Image.Image) -> int:
        """Maximum characters the image can hold."""
        return (image.size[0] * image.size[1] * 3) // 24

    @staticmethod
    def _mod_pix(pix, data: str):
        bits = [format(ord(c), "08b") for c in data]
        it = iter(pix)
        for i, b in enumerate(bits):
            p = list(next(it)[:3] + next(it)[:3] + next(it)[:3])
            for j in range(8):
                if b[j] == "0" and p[j] % 2 != 0:
                    p[j] -= 1
                elif b[j] == "1" and p[j] % 2 == 0:
                    p[j] = p[j] - 1 if p[j] > 0 else 1
            # Terminal flag in last channel
            if i == len(bits) - 1:
                p[-1] = p[-1] | 1      # odd  = end
            else:
                p[-1] = p[-1] & 0xFE   # even = continue
            t = tuple(p)
            yield t[0:3]
            yield t[3:6]
            yield t[6:9]

    @staticmethod
    def encode(image: Image.Image, data: str) -> Image.Image:
        cap = ImageStego.capacity(image)
        if not data:
            raise ValueError("Message cannot be empty.")
        if len(data) > cap:
            raise ValueError(f"Message too long (max ≈ {cap:,} chars for this image).")
        img = image.copy().convert("RGB")
        w = img.size[0]
        x = y = 0
        for px in ImageStego._mod_pix(img.getdata(), data):
            img.putpixel((x, y), px)
            if x == w - 1:
                x = 0
                y += 1
            else:
                x += 1
        return img

    @staticmethod
    def decode(image: Image.Image) -> str:
        img = image.convert("RGB")
        w, h = img.size
        max_groups = (w * h) // 3
        data = ""
        it = iter(img.getdata())
        for _ in range(max_groups):
            try:
                p = list(next(it)[:3] + next(it)[:3] + next(it)[:3])
            except StopIteration:
                break
            bits = "".join("1" if v % 2 else "0" for v in p[:8])
            data += chr(int(bits, 2))
            if p[-1] % 2:
                return data
        raise ValueError("No hidden message found. Image may not be CipherEmbed encoded.")

    @staticmethod
    def encode_secure(image: Image.Image, data: str, pw: str) -> Image.Image:
        """Encode with AES-256-GCM encryption."""
        return ImageStego.encode(image, ENC_MARKER + AESCrypto.encrypt(data, pw))

    @staticmethod
    def decode_auto(image: Image.Image, pw: str = "") -> Tuple[str, bool]:
        """Returns (message, was_encrypted). Raises on wrong password."""
        raw = ImageStego.decode(image)
        if raw.startswith(ENC_MARKER):
            if not pw:
                raise ValueError("Message is encrypted. Please provide the decryption password.")
            return AESCrypto.decrypt(raw[len(ENC_MARKER):], pw), True
        return raw, False


# ──────────────────────────────────────────────────────────────────────────────
# Audio Steganography (WAV LSB)
# ──────────────────────────────────────────────────────────────────────────────
class AudioStego:
    """LSB steganography for WAV audio files."""
    _END = "\x00\x01\x02\x03END\x03\x02\x01\x00"

    @staticmethod
    def capacity(wav_path: str) -> int:
        with wave.open(wav_path, "rb") as f:
            return f.getnframes() // 8

    @staticmethod
    def encode(wav_path: str, data: str, out_path: str):
        payload = data + AudioStego._END
        bits = "".join(format(ord(c), "08b") for c in payload)
        with wave.open(wav_path, "rb") as f:
            params = f.getparams()
            frames = bytearray(f.readframes(f.getnframes()))
        if len(bits) > len(frames):
            raise ValueError(f"Message too long. Max ≈ {len(frames) // 8} chars.")
        for i, b in enumerate(bits):
            frames[i] = (frames[i] & 0xFE) | int(b)
        with wave.open(out_path, "wb") as f:
            f.setparams(params)
            f.writeframes(bytes(frames))

    @staticmethod
    def decode(wav_path: str) -> str:
        with wave.open(wav_path, "rb") as f:
            frames = bytearray(f.readframes(f.getnframes()))
        bits = [str(b & 1) for b in frames]
        buf = ""
        for i in range(0, len(bits) - 7, 8):
            buf += chr(int("".join(bits[i:i + 8]), 2))
            if buf.endswith(AudioStego._END):
                return buf[: -len(AudioStego._END)]
        raise ValueError("No hidden message found in audio file.")


# ──────────────────────────────────────────────────────────────────────────────
# QR Code Steganography
# ──────────────────────────────────────────────────────────────────────────────
class QRStego:
    """Generate QR codes and hide secret messages inside them via LSB."""

    @staticmethod
    def make_qr(content: str, size: int = 400) -> Image.Image:
        if not HAS_QR:
            raise ImportError("Run: pip install qrcode[pil]")
        qr = qrcode.QRCode(
            error_correction=qrcode.constants.ERROR_CORRECT_H,
            box_size=10,
            border=4,
        )
        qr.add_data(content)
        qr.make(fit=True)
        img = qr.make_image(fill_color="black", back_color="white").convert("RGB")
        return img.resize((size, size), Image.Resampling.LANCZOS)

    @staticmethod
    def encode(qr_content: str, hidden: str) -> Image.Image:
        """Generate a QR code and embed a hidden message in it."""
        return ImageStego.encode(QRStego.make_qr(qr_content), hidden)

    @staticmethod
    def decode(image: Image.Image) -> str:
        """Decode the hidden LSB message from a QR image."""
        return ImageStego.decode(image)


# ──────────────────────────────────────────────────────────────────────────────
# Capacity Heatmap
# ──────────────────────────────────────────────────────────────────────────────
class HeatmapGen:
    """Pixel-level visual heatmap of steganographic capacity and usage."""

    @staticmethod
    def generate(image: Image.Image, used_chars: int = 0) -> Image.Image:
        rgb = image.convert("RGB")
        w, h = rgb.size
        pixels = list(rgb.getdata())
        total = (w * h) // 3  # max char groups

        blended = []
        for idx, (r, g, b) in enumerate(pixels):
            gi = idx // 3  # which char group
            if gi < used_chars:
                # Used — warm red overlay
                hr, hg, hb = min(255, r // 4 + 190), g // 8, b // 8
            elif gi < total:
                # Available — cool cyan/blue overlay
                hr, hg, hb = r // 8, min(255, g // 4 + 40), min(255, b // 4 + 150)
            else:
                # Beyond capacity — dim grey
                hr, hg, hb = r // 4, g // 4, b // 4
            blended.append((
                int(r * 0.35 + hr * 0.65),
                int(g * 0.35 + hg * 0.65),
                int(b * 0.35 + hb * 0.65),
            ))

        out = Image.new("RGB", (w, h))
        out.putdata(blended)

        # Legend bar
        bar_h = 54
        final = Image.new("RGB", (w, h + bar_h), (13, 17, 23))
        final.paste(out, (0, 0))
        d = ImageDraw.Draw(final)
        cap = total
        avail = cap - used_chars
        pct = (used_chars / cap * 100) if cap else 0

        d.rectangle([10, h + 12, 30, h + 36], fill=(210, 60, 60))
        d.text((36, h + 17), f"Used: {used_chars:,} chars", fill=(230, 237, 243))
        d.rectangle([190, h + 12, 210, h + 36], fill=(40, 100, 200))
        d.text((216, h + 17), f"Available: {avail:,} chars", fill=(230, 237, 243))
        d.text((w - 250, h + 17), f"Total: {cap:,} | Usage: {pct:.1f}%", fill=(139, 148, 158))
        return final


# ──────────────────────────────────────────────────────────────────────────────
# Report Generator (TXT + PDF)
# ──────────────────────────────────────────────────────────────────────────────
class ReportGen:
    """Generate steganography analysis reports in TXT or PDF format."""

    @staticmethod
    def txt(img_path: str, image: Image.Image, used: int, out: str):
        w, h = image.size
        cap = ImageStego.capacity(image)
        pct = (used / cap * 100) if cap else 0
        kb = os.path.getsize(img_path) / 1024 if os.path.exists(img_path) else 0
        sep = "─" * 56
        lines = [
            "┌─────────────────────────────────────────────────────────┐",
            "│          COVERT — STEGANOGRAPHY REPORT                │",
            "└─────────────────────────────────────────────────────────┘",
            "",
            f"  Generated    : {datetime.now().strftime('%Y-%m-%d  %H:%M:%S')}",
            f"  Tool         : Covert",
            "", sep, "  IMAGE DETAILS", sep,
            f"  File         : {os.path.basename(img_path)}",
            f"  Dimensions   : {w} × {h} pixels",
            f"  Total Pixels : {w * h:,}",
            f"  File Size    : {kb:.2f} KB",
            f"  Color Mode   : {image.mode}",
            "", sep, "  STEGANOGRAPHY ANALYSIS", sep,
            f"  Max Capacity : {cap:,} characters",
            f"  Used         : {used:,} characters",
            f"  Available    : {cap - used:,} characters",
            f"  Usage        : {pct:.2f}%",
            "", sep, "  ALGORITHM", sep,
            "  Method       : LSB (Least Significant Bit)",
            "  Bits/Channel : 1 per RGB channel",
            "  Bits/Char    : 8 (ASCII encoding)",
            "  Pixels/Char  : 3 pixels",
            "  Encryption   : AES-256-GCM (optional)",
            "", "═" * 56,
        ]
        with open(out, "w", encoding="utf-8") as f:
            f.write("\n".join(lines))

    @staticmethod
    def pdf(img_path: str, image: Image.Image, used: int, out: str):
        if not HAS_PDF:
            raise ImportError("Run: pip install reportlab")
        w, h = image.size
        cap = ImageStego.capacity(image)
        pct = (used / cap * 100) if cap else 0
        kb = os.path.getsize(img_path) / 1024 if os.path.exists(img_path) else 0

        doc = SimpleDocTemplate(
            out, pagesize=A4,
            leftMargin=2 * cm, rightMargin=2 * cm,
            topMargin=2 * cm, bottomMargin=2 * cm,
        )
        ts = TableStyle([
            ("FONTNAME", (0, 0), (0, -1), "Helvetica-Bold"),
            ("FONTSIZE", (0, 0), (-1, -1), 10),
            ("TEXTCOLOR", (0, 0), (-1, -1), HexColor("#e6edf3")),
            ("ROWBACKGROUNDS", (0, 0), (-1, -1), [HexColor("#0d1117"), HexColor("#161b22")]),
            ("BACKGROUND", (0, 0), (0, -1), HexColor("#21262d")),
            ("GRID", (0, 0), (-1, -1), 0.5, HexColor("#30363d")),
            ("PADDING", (0, 0), (-1, -1), 8),
        ])
        ca = HexColor("#58a6ff")
        cd = HexColor("#8b949e")
        h2s = ParagraphStyle("h2", fontSize=13, fontName="Helvetica-Bold",
                             textColor=ca, spaceBefore=14, spaceAfter=6)
        ns = ParagraphStyle("ns", fontSize=9, fontName="Helvetica-Oblique",
                            textColor=cd, spaceBefore=10)

        def sec(title, rows):
            t = Table(rows, colWidths=[5 * cm, 10 * cm])
            t.setStyle(ts)
            return [Paragraph(title, h2s), t]

        ts_t = ParagraphStyle("tt", fontSize=22, fontName="Helvetica-Bold",
                              textColor=ca, alignment=1, spaceAfter=4)
        ts_s = ParagraphStyle("ts", fontSize=11, fontName="Helvetica",
                              textColor=cd, alignment=1, spaceAfter=20)

        elems = [
            Paragraph("Covert", ts_t),
            Paragraph("Steganography Analysis Report", ts_s),
            Spacer(1, 0.3 * cm),
        ]
        elems += sec("Report Info", [
            ["Author", "Ankush Rawat"],
            ["Generated", datetime.now().strftime("%Y-%m-%d %H:%M:%S")],
            ["Tool", "Covert"],
        ])
        elems += sec("Image Details", [
            ["File", os.path.basename(img_path)],
            ["Dimensions", f"{w} × {h} px"],
            ["Total Pixels", f"{w * h:,}"],
            ["File Size", f"{kb:.2f} KB"],
            ["Mode", image.mode],
        ])
        elems += sec("Capacity Analysis", [
            ["Max Capacity", f"{cap:,} chars"],
            ["Used", f"{used:,} chars"],
            ["Available", f"{cap - used:,} chars"],
            ["Usage", f"{pct:.2f}%"],
        ])
        elems += sec("Algorithm", [
            ["Method", "LSB (Least Significant Bit)"],
            ["Bits/Char", "8 bits"],
            ["Pixels/Char", "3 pixels"],
            ["Encryption", "AES-256-GCM (optional)"],
        ])
        elems.append(Spacer(1, 0.6 * cm))
        elems.append(Paragraph(
            "LSB encoding modifies only the least significant bit of each RGB channel. "
            "The change is visually imperceptible (PSNR typically > 50 dB). "
            "Combine with AES-256-GCM for maximum security.", ns))
        doc.build(elems)
