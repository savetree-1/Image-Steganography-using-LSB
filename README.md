# Covert

**Image and audio steganography with AES-256-GCM encryption**

[![Python](https://img.shields.io/badge/Python-3.11%2B-blue?style=flat-square)](https://python.org)
[![License](https://img.shields.io/badge/License-MIT-green?style=flat-square)](LICENSE)
[![Platform](https://img.shields.io/badge/Platform-macOS%20%7C%20Windows%20%7C%20Linux-lightgrey?style=flat-square)](#setup)

Covert is a desktop application that hides secret messages inside ordinary images, WAV audio files, and QR codes using [Least Significant Bit (LSB)](#algorithm) steganography. Messages can be optionally secured with [AES-256-GCM](#encryption) authenticated encryption before embedding, making hidden data both invisible and cryptographically protected.

---

## Table of Contents

- [Features](#features)
- [Screenshots](#screenshots)
- [Setup](#setup)
- [Usage — GUI](#usage--gui)
- [Usage — CLI](#usage--cli)
- [Algorithm](#algorithm)
- [Encryption](#encryption)
- [Project Structure](#project-structure)
- [Dependencies](#dependencies)
- [Author](#author)

---

## Features

| Feature | Description |
|---|---|
| [Image Steganography](#image-steganography) | Encode and decode secret text in PNG and JPEG images |
| [Audio Steganography](#audio-steganography) | Hide messages inside WAV audio files |
| [QR Code Steganography](#qr-code-steganography) | Generate QR codes with embedded hidden messages |
| [AES-256-GCM Encryption](#encryption) | Authenticated encryption applied before embedding |
| [Capacity Heatmap](#heatmap) | Pixel-level visualisation of encoding capacity and usage |
| [Batch Processing](#batch-processing) | Encode or decode multiple images in one operation |
| [Analysis Reports](#reports) | Export reports as plain text or PDF |
| [CLI Mode](#usage--cli) | All features available from the command line |

---

## Setup

**Requirements:** Python 3.11 or later.

```bash
# Clone the repository
git clone https://github.com/savetree-1/Image-Steganography-using-LSB.git
cd Image-Steganography-using-LSB

# Create and activate virtual environment
python3 -m venv venv
source venv/bin/activate        # macOS / Linux
venv\Scripts\activate.bat       # Windows

# Install dependencies
pip install -r requirements.txt

# Launch the GUI
python3 app.py
```

Or use the included launch script:

```bash
bash run.sh
```

> The launch script creates the virtual environment and installs dependencies automatically on first run.

---

## Usage — GUI

Launch the application with:

```bash
python3 app.py
```

The sidebar on the left provides access to all eight modules. Click any section to open it.

### Image Steganography

1. Navigate to **Image** in the sidebar.
2. Select the **Encode** tab.
3. Click **Select Image** to choose a cover image (PNG or JPEG).
4. Type your secret message in the text area.
5. Optionally enable **AES-256-GCM Encryption** and enter a password.
6. Click **Encode and Save** to export the stego image as a PNG.

To recover a message:
1. Select the **Decode** tab.
2. Load the encoded image.
3. If the message was encrypted, enable the encryption toggle and enter the password.
4. Click **Decode**.

### Audio Steganography

1. Navigate to **Audio** in the sidebar.
2. Select the **Encode** tab.
3. Choose a WAV file and type your message.
4. Click **Encode into Audio**. The output is saved with an `_encoded` suffix by default.

### QR Code Steganography

1. Navigate to **QR Code** in the sidebar.
2. Enter the visible QR code content (URL or text).
3. Enter the hidden message to embed via LSB.
4. Click **Save QR with Hidden Message**.

### Heatmap

The heatmap overlays a colour map on the image:
- Red pixels indicate regions that have been used for encoding.
- Blue pixels indicate capacity still available.

1. Navigate to **Heatmap** in the sidebar.
2. Select an image and enter the number of characters encoded (0 for a full capacity overview).
3. Click **Generate Heatmap**.

### Batch Processing

1. Navigate to **Batch** in the sidebar.
2. Select **Encode** or **Decode** mode.
3. Add images with **Add Images**.
4. For encode mode, enter the message, select an output directory, and click **Run Batch**.

### Reports

1. Navigate to **Report** in the sidebar.
2. Select the image to analyse.
3. Click **Auto-detect from Image** to find encoded characters, or enter the count manually.
4. Choose **Plain Text** or **PDF** format.
5. Click **Generate and Save Report**.

---

## Usage — CLI

All features are accessible from the command line without launching the GUI.

```bash
python3 app.py <subcommand> [options]
```

### Image — Encode and Decode

```bash
# Encode a message into an image
python3 app.py encode \
    --image   photo.png \
    --message "your secret message" \
    --output  encoded.png

# Encode with AES-256-GCM encryption
python3 app.py encode \
    --image   photo.png \
    --message "your secret message" \
    --output  encoded.png \
    --encrypt \
    --password "your-passphrase"

# Decode
python3 app.py decode --image encoded.png

# Decode encrypted
python3 app.py decode \
    --image    encoded.png \
    --password "your-passphrase"
```

### Audio — Encode and Decode

```bash
python3 app.py audio-encode \
    --wav     recording.wav \
    --message "hidden audio message" \
    --output  recording_encoded.wav

python3 app.py audio-decode --wav recording_encoded.wav
```

### QR Code

```bash
python3 app.py qr-encode \
    --content "https://example.com" \
    --message "hidden note here" \
    --output  qr.png

python3 app.py decode --image qr.png
```

### Heatmap

```bash
python3 app.py heatmap \
    --image  photo.png \
    --used   150 \
    --output heatmap.png
```

### Reports

```bash
# Plain text report
python3 app.py report \
    --image  encoded.png \
    --used   150 \
    --format txt \
    --output report.txt

# PDF report (requires reportlab)
python3 app.py report \
    --image  encoded.png \
    --used   150 \
    --format pdf \
    --output report.pdf
```

### All Subcommands

| Subcommand | Description |
|---|---|
| `encode` | Embed text in a PNG or JPEG image |
| `decode` | Extract hidden text from an image |
| `audio-encode` | Embed text in a WAV audio file |
| `audio-decode` | Extract hidden text from a WAV file |
| `qr-encode` | Generate a QR code with a hidden message |
| `heatmap` | Produce a pixel capacity heatmap |
| `report` | Export an analysis report |

---

## Algorithm

Covert uses **1-bit LSB (Least Significant Bit) encoding**.

Each character in the message is converted to its 8-bit ASCII binary representation. Those 8 bits are distributed one bit per RGB channel across 3 consecutive pixels. Only the least significant bit of each channel is overwritten, so the visual change to the image is imperceptible to the human eye.

**Capacity formula:**

```
max_chars = (width * height * 3) / 24
          = (width * height) / 8
```

A 1920 x 1080 image can hold approximately **259,200 characters**.

An end-of-message flag is written into the last pixel group by setting its final channel byte to an odd value. The decoder reads pixels in sequence until this flag is encountered.

**Signal quality:** The peak signal-to-noise ratio (PSNR) of an LSB-encoded image is typically above 50 dB, making it indistinguishable from the original by visual inspection or standard image quality metrics.

---

## Encryption

When encryption is enabled, the message is processed through **AES-256-GCM** (Galois/Counter Mode) before embedding.

AES-256-GCM is an authenticated encryption scheme. It provides:
- **Confidentiality** — the ciphertext is computationally indistinguishable from random data without the key.
- **Integrity** — any modification to the ciphertext is detected with overwhelming probability.
- **Authentication** — the message origin is verified.

**Implementation:**
1. A 256-bit key is derived from the password using SHA-256.
2. A random 96-bit nonce is generated using a cryptographically secure random number generator.
3. The plaintext is encrypted with AES-256-GCM to produce the ciphertext and a 128-bit authentication tag.
4. The nonce and ciphertext are concatenated, hex-encoded, and prefixed with `COVERT_ENC:` before LSB embedding.

Decryption requires the identical password. If the password is incorrect or the ciphertext has been tampered with, decryption fails with an authentication error.

---

## Project Structure

```
Image-Steganography-using-LSB/
├── app.py              Application entry point and GUI (Tkinter, Apple HIG)
├── engine.py           Steganography, cryptography, and report logic
├── requirements.txt    Python dependencies
├── run.sh              One-command launch script
├── README.md           This file
├── LICENSE             MIT licence
└── assets/             UI assets (icons, backgrounds)
```

---

## Dependencies

| Package | Version | Purpose |
|---|---|---|
| [Pillow](https://python-pillow.org) | >= 10.0.0 | Image reading, writing, and processing |
| [cryptography](https://cryptography.io) | >= 42.0.0 | AES-256-GCM encryption and decryption |
| [qrcode](https://github.com/lincolnloop/python-qrcode) | >= 7.4.0 | QR code image generation |
| [reportlab](https://www.reportlab.com) | >= 4.0.0 | PDF report generation |

Install all at once:

```bash
pip install -r requirements.txt
```

---

## Author

**Ankush Rawat**

[github.com/savetree-1](https://github.com/savetree-1)

---

## License

This project is licensed under the [MIT License](LICENSE).
