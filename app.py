"""
Covert
LSB Steganography with AES-256 encryption.
Apple Human Interface Guidelines edition.
Author: Ankush Rawat
"""

import os
import sys
import argparse
import threading
import tkinter.font as tkFont
from tkinter import *
from tkinter import messagebox, filedialog
from typing import Optional, List
from PIL import Image, ImageTk

from engine import (
    ImageStego, AudioStego, QRStego,
    HeatmapGen, ReportGen, AESCrypto,
    HAS_CRYPTO, HAS_QR, HAS_PDF, ENC_MARKER,
)

import platform as _platform
HAS_DND = False
_RootClass = Tk          # tkinterdnd2 causes SIGABORT on macOS — disabled

# ── Apple Dark Mode colour tokens ─────────────────────────────────────────────
BG        = "#1C1C1E"   # systemBackground
SIDEBAR   = "#111113"   # slightly deeper than bg
SURF1     = "#2C2C2E"   # secondarySystemBackground
SURF2     = "#3A3A3C"   # tertiarySystemBackground
SEP       = "#38383A"   # opaqueSeparator
TEXT      = "#FFFFFF"   # label
TEXT2     = "#9A9AA5"   # secondaryLabel
TEXT3     = "#636366"   # tertiaryLabel
ACCENT    = "#0A84FF"   # systemBlue  (dark mode)
GREEN     = "#32D74B"   # systemGreen (dark mode)
RED       = "#FF453A"   # systemRed   (dark mode)
ORANGE    = "#FF9F0A"   # systemOrange
INDIGO    = "#5E5CE6"   # systemIndigo
PURPLE    = "#BF5AF2"   # systemPurple
FILL      = "#46464E"   # systemFill  (dark mode)

NAV_HOVER  = "#1C1C20"
NAV_ACTIVE = "#2A2A2E"

# ── Typography — Helvetica Neue (SF Pro proxy) ────────────────────────────────
# All sizes are in typographic points to match Apple HIG spec.
_F = "Helvetica Neue"
_M = "Menlo"            # monospace: Menlo → Monaco fallback

FONT_LARGE_TITLE = (_F, 26, "bold")
FONT_TITLE1      = (_F, 22, "bold")
FONT_TITLE2      = (_F, 17, "bold")
FONT_TITLE3      = (_F, 15, "bold")
FONT_HEADLINE    = (_F, 13, "bold")
FONT_BODY        = (_F, 13)
FONT_CALLOUT     = (_F, 12)
FONT_SUBHEAD     = (_F, 11)
FONT_FOOTNOTE    = (_F, 10)
FONT_CAPTION     = (_F, 10)
FONT_MONO        = (_M, 12)

WIN_W, WIN_H = 960, 620
SIDEBAR_W    = 210
PAD          = 20       # content padding
SP           = 8        # base spacing unit

# ── Thin progress bar ─────────────────────────────────────────────────────────
class ProgressBar(Frame):
    def __init__(self, parent, h=4, color=ACCENT, **kw):
        super().__init__(parent, bg=SURF2, height=h, **kw)
        self._bar = Frame(self, bg=color, height=h)
        self._bar.place(x=0, y=0, relwidth=0, height=h)

    def set(self, pct: float):
        self._bar.place(relwidth=max(0, min(100, pct)) / 100)
        self.update_idletasks()

# ── Flat button (Frame + Label) — no Canvas, no emojis ───────────────────────
class Btn(Frame):
    _STYLES = {
        "primary":   (ACCENT,  TEXT,  "#0073EE"),
        "secondary": (SURF2,   TEXT2, SURF1),
        "ghost":     (SURF1,   TEXT2, SURF2),
        "success":   (GREEN,   "#000000", "#28C040"),
        "danger":    (RED,     TEXT,  "#E53030"),
        "orange":    (ORANGE,  "#000000", "#E08A00"),
    }

    def __init__(self, parent, text="", command=None, style="primary",
                 width=None, pady=7, **kw):
        bg, fg, hover = self._STYLES.get(style, self._STYLES["primary"])
        super().__init__(parent, bg=bg, cursor="hand2", **kw)
        self._bg, self._hover = bg, hover
        lbl = Label(self, text=text, font=FONT_CALLOUT, bg=bg, fg=fg,
                    padx=16, pady=pady)
        if width:
            lbl.configure(width=width)
        lbl.pack()
        self._lbl = lbl
        for w in (self, lbl):
            w.bind("<Button-1>", lambda _: command() if command else None)
            w.bind("<Enter>",    lambda _: self._hover_on())
            w.bind("<Leave>",    lambda _: self._hover_off())

    def _hover_on(self):
        self.configure(bg=self._hover)
        self._lbl.configure(bg=self._hover)

    def _hover_off(self):
        self.configure(bg=self._bg)
        self._lbl.configure(bg=self._bg)

# ── Main Application ──────────────────────────────────────────────────────────
class CipherEmbedApp:
    def __init__(self, root: Tk):
        self.root = root
        self._nav_items: List  = []      # (outer_frame, accent_bar, label_widget, fn)
        self._active_nav: int  = -1
        # State
        self._enc_img:    Optional[Image.Image] = None
        self._enc_path    = ""
        self._dec_img:    Optional[Image.Image] = None
        self._hm_img:     Optional[Image.Image] = None
        self._hm_result:  Optional[Image.Image] = None
        self._rep_img:    Optional[Image.Image] = None
        self._rep_path    = ""
        self._batch_files: List[str] = []
        self._cfg_root()
        self._init_fonts()
        self._build_shell()

    # ── Root ──────────────────────────────────────────────────────────────────
    def _cfg_root(self):
        self.root.title("Covert")
        self.root.geometry(f"{WIN_W}x{WIN_H}")
        self.root.resizable(True, True)
        self.root.minsize(860, 560)
        self.root.configure(bg=BG)
        sw = self.root.winfo_screenwidth()
        sh = self.root.winfo_screenheight()
        self.root.geometry(f"+{(sw - WIN_W)//2}+{(sh - WIN_H)//2}")

    def _init_fonts(self):
        """Prefer .AppleSystemUIFont (SF Pro) if available, fall back to Helvetica Neue."""
        global _F, _M
        global FONT_LARGE_TITLE, FONT_TITLE1, FONT_TITLE2, FONT_TITLE3
        global FONT_HEADLINE, FONT_BODY, FONT_CALLOUT, FONT_SUBHEAD
        global FONT_FOOTNOTE, FONT_CAPTION, FONT_MONO
        fams = tkFont.families(self.root)
        for f in (".AppleSystemUIFont", "Helvetica Neue", "Helvetica", "Arial"):
            if f in fams:
                _F = f
                break
        for m in ("SF Mono", "Menlo", "Monaco", "Courier New"):
            if m in fams:
                _M = m
                break
        FONT_LARGE_TITLE = (_F, 26, "bold")
        FONT_TITLE1      = (_F, 22, "bold")
        FONT_TITLE2      = (_F, 17, "bold")
        FONT_TITLE3      = (_F, 15, "bold")
        FONT_HEADLINE    = (_F, 13, "bold")
        FONT_BODY        = (_F, 13)
        FONT_CALLOUT     = (_F, 12)
        FONT_SUBHEAD     = (_F, 11)
        FONT_FOOTNOTE    = (_F, 10)
        FONT_CAPTION     = (_F, 10)
        FONT_MONO        = (_M, 12)

    # ── Shell ─────────────────────────────────────────────────────────────────
    def _build_shell(self):
        outer = Frame(self.root, bg=BG)
        outer.pack(fill=BOTH, expand=True)

        # Sidebar
        sb = Frame(outer, bg=SIDEBAR, width=SIDEBAR_W)
        sb.pack(side=LEFT, fill=Y)
        sb.pack_propagate(False)
        Frame(outer, bg=SEP, width=1).pack(side=LEFT, fill=Y)

        # Content
        self._content = Frame(outer, bg=BG)
        self._content.pack(side=LEFT, fill=BOTH, expand=True)

        self._build_sidebar(sb)

    def _build_sidebar(self, parent):
        # App name
        hdr = Frame(parent, bg=SIDEBAR, height=56)
        hdr.pack(fill=X)
        hdr.pack_propagate(False)
        Label(hdr, text="Covert",
              font=FONT_HEADLINE, bg=SIDEBAR, fg=TEXT).pack(
            side=LEFT, padx=18, pady=18)
        Frame(parent, bg=SEP, height=1).pack(fill=X)

        # Navigation section label
        Label(parent, text="NAVIGATION", font=FONT_CAPTION,
              bg=SIDEBAR, fg=TEXT3).pack(anchor=W, padx=18, pady=(14, 4))

        nav_items = [
            ("Home",         self._p_home),
            ("Image",        self._p_image),
            ("Audio",        self._p_audio),
            ("QR Code",      self._p_qr),
            ("Heatmap",      self._p_heatmap),
            ("Batch",        self._p_batch),
            ("Report",       self._p_report),
            ("CLI Guide",    self._p_cli),
        ]
        self._nav_fns = []
        for label, fn in nav_items:
            activate = self._make_nav_item(parent, label, fn)
            self._nav_fns.append(activate)

        self._build_dep_status(parent)
        self._nav_fns[0]()   # Home selected by default

    def _make_nav_item(self, parent, label, fn):
        idx  = len(self._nav_items)
        outer = Frame(parent, bg=SIDEBAR, cursor="hand2")
        outer.pack(fill=X)

        acc = Frame(outer, bg=SIDEBAR, width=3)
        acc.pack(side=LEFT, fill=Y)

        lbl = Label(outer, text=label, font=FONT_BODY,
                    bg=SIDEBAR, fg=TEXT2,
                    anchor=W, padx=12, pady=9)
        lbl.pack(side=LEFT, fill=X, expand=True)
        self._nav_items.append((outer, acc, lbl))

        def activate():
            for i, (of, ab, lb) in enumerate(self._nav_items):
                if i == idx:
                    of.configure(bg=NAV_ACTIVE)
                    ab.configure(bg=ACCENT)
                    lb.configure(bg=NAV_ACTIVE, fg=TEXT, font=FONT_HEADLINE)
                else:
                    of.configure(bg=SIDEBAR)
                    ab.configure(bg=SIDEBAR)
                    lb.configure(bg=SIDEBAR, fg=TEXT2, font=FONT_BODY)
            self._switch(fn)

        def on_enter(_):
            if self._nav_items[idx][0].cget("bg") != NAV_ACTIVE:
                outer.configure(bg=NAV_HOVER)
                lbl.configure(bg=NAV_HOVER)

        def on_leave(_):
            if self._nav_items[idx][0].cget("bg") != NAV_ACTIVE:
                outer.configure(bg=SIDEBAR)
                lbl.configure(bg=SIDEBAR)

        for w in (outer, lbl):
            w.bind("<Button-1>", lambda _: activate())
            w.bind("<Enter>", on_enter)
            w.bind("<Leave>", on_leave)
        return activate

    def _build_dep_status(self, parent):
        Frame(parent, bg=SEP, height=1).pack(side=BOTTOM, fill=X)
        dep = Frame(parent, bg=SIDEBAR)
        dep.pack(side=BOTTOM, fill=X, padx=18, pady=12)
        Label(dep, text="DEPENDENCIES", font=FONT_CAPTION,
              bg=SIDEBAR, fg=TEXT3).pack(anchor=W, pady=(0, 6))
        items = [
            ("Pillow",      True),
            ("AES-256",     HAS_CRYPTO),
            ("QR Code",     HAS_QR),
            ("PDF Reports", HAS_PDF),
        ]
        for name, ok in items:
            row = Frame(dep, bg=SIDEBAR)
            row.pack(fill=X, pady=2)
            Label(row, text="●", font=FONT_CAPTION,
                  bg=SIDEBAR, fg=GREEN if ok else RED).pack(side=LEFT)
            Label(row, text=f"  {name}", font=FONT_CAPTION,
                  bg=SIDEBAR, fg=TEXT2 if ok else RED).pack(side=LEFT)

    # ── Navigation switch ─────────────────────────────────────────────────────
    def _switch(self, fn):
        for w in self._content.winfo_children():
            w.destroy()
        p = Frame(self._content, bg=BG)
        p.pack(fill=BOTH, expand=True)
        fn(p)

    # ── Component helpers ─────────────────────────────────────────────────────
    def _section_label(self, parent, text, row=None):
        """Small all-caps secondary section header — Apple HIG style."""
        lbl = Label(parent, text=text.upper(), font=FONT_CAPTION,
                    bg=BG, fg=TEXT3, anchor=W)
        if row is not None:
            lbl.grid(row=row, sticky=W, pady=(SP * 2, 4))
        else:
            lbl.pack(anchor=W, pady=(SP * 2, 4))
        return lbl

    def _content_label(self, parent, text, style="title", row=None):
        fonts = {"title": FONT_HEADLINE, "body": FONT_BODY,
                 "sub": FONT_CALLOUT, "small": FONT_CALLOUT}
        colors= {"title": TEXT, "body": TEXT, "sub": TEXT2, "small": TEXT3}
        lbl = Label(parent, text=text, font=fonts[style],
                    bg=BG, fg=colors[style], anchor=W)
        if row is not None:
            lbl.grid(row=row, sticky=W)
        else:
            lbl.pack(anchor=W)
        return lbl

    def _sep(self, parent, row=None):
        f = Frame(parent, bg=SEP, height=1)
        if row is not None:
            f.grid(row=row, sticky=EW, pady=SP)
        else:
            f.pack(fill=X, pady=SP)
        return f

    def _text_area(self, parent, height=6, editable=True, fg=TEXT, row=None):
        outer = Frame(parent, bg=SEP, padx=1, pady=1)
        inner = Frame(outer, bg=SURF1)
        inner.pack(fill=BOTH, expand=True)
        t = Text(inner, bg=SURF1, fg=fg, insertbackground=ACCENT,
                 relief="flat", bd=0, font=FONT_BODY, height=height,
                 wrap=WORD, padx=10, pady=8,
                 state=NORMAL if editable else DISABLED)
        t.pack(fill=BOTH, expand=True)
        if row is not None:
            outer.grid(row=row, sticky=EW)
        else:
            outer.pack(fill=X)
        return outer, t

    def _entry(self, parent, row=None):
        outer = Frame(parent, bg=SEP, padx=1, pady=1)
        inner = Frame(outer, bg=SURF1)
        inner.pack(fill=X)
        e = Entry(inner, bg=SURF1, fg=TEXT, insertbackground=ACCENT,
                  relief="flat", bd=0, font=FONT_BODY,
                  highlightthickness=0)
        e.pack(padx=10, pady=7, fill=X, expand=True)
        if row is not None:
            outer.grid(row=row, sticky=EW)
        else:
            outer.pack(fill=X)
        return e

    def _pw_field(self, parent, row=None):
        wrap = Frame(parent, bg=BG)
        outer = Frame(wrap, bg=SEP, padx=1, pady=1)
        outer.pack(fill=X)
        inner = Frame(outer, bg=SURF1)
        inner.pack(fill=X)
        e = Entry(inner, bg=SURF1, fg=TEXT, insertbackground=ACCENT,
                  relief="flat", bd=0, font=FONT_BODY,
                  highlightthickness=0, show="●")
        e.pack(side=LEFT, padx=(10, 0), pady=7, fill=X, expand=True)
        toggle = Label(inner, text="Show", font=FONT_CAPTION,
                       bg=SURF1, fg=TEXT3, cursor="hand2", padx=8)
        toggle.pack(side=LEFT)
        toggle.bind("<Button-1>", lambda _: self._toggle_pw(e, toggle))
        if row is not None:
            wrap.grid(row=row, sticky=EW, pady=(4, SP))
        else:
            wrap.pack(fill=X, pady=(4, SP))
        return wrap, e

    def _toggle_pw(self, entry, toggle):
        if entry.cget("show") == "●":
            entry.configure(show="")
            toggle.configure(text="Hide")
        else:
            entry.configure(show="●")
            toggle.configure(text="Show")

    def _img_drop_zone(self, parent, w=256, h=172):
        outer = Frame(parent, bg=SURF1, width=w, height=h)
        outer.pack_propagate(False)
        lbl = Label(outer,
                    text="Click to select image",
                    font=FONT_CALLOUT, bg=SURF1, fg=TEXT3,
                    cursor="hand2", justify=CENTER)
        lbl.pack(expand=True)
        return outer, lbl

    def _set_preview(self, lbl, path, size=(254, 170)):
        try:
            img = Image.open(path)
            img.thumbnail(size, Image.Resampling.LANCZOS)
            tk_img = ImageTk.PhotoImage(img)
            lbl.configure(image=tk_img, text="", compound=CENTER)
            lbl.image = tk_img
        except Exception:
            pass

    def _tab_bar(self, parent, tabs):
        """Segmented-control styled tab bar."""
        bar = Frame(parent, bg=SURF1, height=40)
        bar.pack(fill=X)
        bar.pack_propagate(False)
        Frame(parent, bg=SEP, height=1).pack(fill=X)
        content = Frame(parent, bg=BG)
        content.pack(fill=BOTH, expand=True)
        frames = {t: Frame(content, bg=BG) for t in tabs}
        btns   = {}

        def show(name):
            for t, f in frames.items():
                if t == name:
                    f.pack(fill=BOTH, expand=True)
                else:
                    f.pack_forget()
            for t, b in btns.items():
                b.configure(fg=TEXT if t == name else TEXT3,
                            font=FONT_CALLOUT if t == name else FONT_CALLOUT)
                b["bg"] = SURF2 if t == name else SURF1

        for tab in tabs:
            b = Label(bar, text=tab, font=FONT_CALLOUT,
                      bg=SURF1, fg=TEXT3, padx=24, pady=10,
                      cursor="hand2")
            b.pack(side=LEFT)
            b.bind("<Button-1>", lambda e, t=tab: show(t))
            btns[tab] = b
        show(tabs[0])
        return frames

    # ─────────────────────────────────────────────────────────────────────────
    # HOME
    # ─────────────────────────────────────────────────────────────────────────
    def _p_home(self, parent):
        hdr = Frame(parent, bg=BG)
        hdr.pack(fill=X, padx=PAD, pady=(PAD + 4, 4))
        Label(hdr, text="Covert", font=FONT_LARGE_TITLE,
              bg=BG, fg=TEXT).pack(anchor=W)
        Label(hdr, text="LSB steganography with AES-256 encryption  —  Ankush Rawat",
              font=FONT_BODY, bg=BG, fg=TEXT2).pack(anchor=W, pady=(4, 0))

        self._sep(parent)

        # Feature grid
        grid = Frame(parent, bg=BG)
        grid.pack(padx=PAD, pady=(0, PAD), fill=BOTH, expand=True)

        cards = [
            ("Image",       "Encode & decode text in PNG / JPEG",     GREEN,  1),
            ("Audio",       "Hide messages inside WAV audio files",    ACCENT, 2),
            ("QR Code",     "Embed hidden data inside QR images",      ORANGE, 3),
            ("Heatmap",     "Visualise pixel capacity usage",          INDIGO, 4),
            ("Batch",       "Process multiple images at once",         PURPLE, 5),
            ("Report",      "Export analysis report as TXT or PDF",   RED,    6),
            ("CLI",         "Full command-line interface support",     ACCENT, 7),
            ("AES-256",     "Military-grade authenticated encryption", GREEN,  1),
        ]
        for i, (title, desc, color, nav_idx) in enumerate(cards):
            r, c = divmod(i, 4)
            card = self._home_card(grid, title, desc, color,
                                   lambda idx=nav_idx: self._nav_fns[idx]())
            card.grid(row=r, column=c, padx=6, pady=6, sticky=NSEW)
        for c in range(4):
            grid.columnconfigure(c, weight=1)

    def _home_card(self, parent, title, desc, color, fn):
        card = Frame(parent, bg=SURF1, cursor="hand2")
        acc  = Frame(card, bg=color, height=2)
        acc.pack(fill=X)
        body = Frame(card, bg=SURF1, padx=14, pady=12)
        body.pack(fill=BOTH, expand=True)
        tl = Label(body, text=title, font=FONT_HEADLINE, bg=SURF1, fg=TEXT)
        tl.pack(anchor=W)
        dl = Label(body, text=desc, font=FONT_CAPTION, bg=SURF1,
                   fg=TEXT2, justify=LEFT, wraplength=170)
        dl.pack(anchor=W, pady=(2, 0))
        non = [card, body, tl, dl]

        def enter(_):
            for w in non: w.configure(bg=SURF2)
        def leave(_):
            for w in non: w.configure(bg=SURF1)

        for w in non + [acc]:
            w.bind("<Button-1>", lambda _: fn())
            w.bind("<Enter>", enter)
            w.bind("<Leave>", leave)
        return card

    # ─────────────────────────────────────────────────────────────────────────
    # IMAGE STEGANOGRAPHY
    # ─────────────────────────────────────────────────────────────────────────
    def _p_image(self, parent):
        tabs = self._tab_bar(parent, ["Encode", "Decode"])
        self._build_encode_tab(tabs["Encode"])
        self._build_decode_tab(tabs["Decode"])

    # ── Encode ────────────────────────────────────────────────────────────────
    def _build_encode_tab(self, parent):
        self._enc_img = None
        self._enc_path = ""

        body = Frame(parent, bg=BG)
        body.pack(fill=BOTH, expand=True, padx=PAD, pady=PAD)

        # ── Left column: image
        left = Frame(body, bg=BG, width=274)
        left.pack(side=LEFT, fill=Y)
        left.pack_propagate(False)

        self._section_label(left, "Cover Image")
        pf, self._enc_prev = self._img_drop_zone(left)
        pf.pack(pady=(0, SP))
        self._enc_prev.bind("<Button-1>", lambda _: self._browse_enc())
        self._enc_meta = Label(left, text="No image selected",
                               font=FONT_CAPTION, bg=BG, fg=TEXT3,
                               anchor=W, justify=LEFT, wraplength=260)
        self._enc_meta.pack(anchor=W, pady=(0, SP))
        Btn(left, text="Select Image", command=self._browse_enc,
            style="ghost").pack(anchor=W)

        # ── Divider
        Frame(body, bg=SEP, width=1).pack(side=LEFT, fill=Y, padx=PAD, pady=4)

        # ── Right column: message + options
        right = Frame(body, bg=BG)
        right.pack(side=LEFT, fill=BOTH, expand=True)
        right.columnconfigure(0, weight=1)

        self._section_label(right, "Secret Message", row=0)
        _, self._enc_msg = self._text_area(right, height=7, row=1)
        self._enc_char_var = StringVar(value="0 characters")
        Label(right, textvariable=self._enc_char_var,
              font=FONT_CAPTION, bg=BG, fg=TEXT3, anchor=W).grid(
            row=2, sticky=W, pady=(4, 0))
        self._enc_msg.bind("<KeyRelease>", lambda _: self._update_enc_chars())

        # Encryption toggle
        self._enc_aes = BooleanVar(value=False)
        enc_row = Frame(right, bg=BG)
        enc_row.grid(row=3, sticky=W, pady=(SP * 2, 0))
        Checkbutton(enc_row, text="AES-256-GCM Encryption",
                    variable=self._enc_aes,
                    bg=BG, fg=TEXT, selectcolor=SURF2,
                    activebackground=BG, activeforeground=TEXT,
                    font=FONT_BODY, bd=0, highlightthickness=0,
                    command=self._toggle_enc_pw).pack(side=LEFT)

        self._enc_pw_wrap, self._enc_pw = self._pw_field(right, row=4)
        self._enc_pw_wrap.grid_remove()

        # Buttons
        br = Frame(right, bg=BG)
        br.grid(row=5, sticky=W, pady=(SP * 2, 0))
        Btn(br, text="Clear", command=self._clear_enc, style="ghost").pack(
            side=LEFT, padx=(0, SP))
        Btn(br, text="Encode and Save", command=self._do_encode,
            style="success").pack(side=LEFT)

    def _browse_enc(self):
        p = filedialog.askopenfilename(
            filetypes=[("Images", "*.png *.jpg *.jpeg"), ("All Files", "*.*")])
        if p:
            self._load_enc_image(p)

    def _load_enc_image(self, path):
        try:
            img = Image.open(path)
            self._enc_img  = img
            self._enc_path = path
            self._set_preview(self._enc_prev, path)
            w, h = img.size
            cap = ImageStego.capacity(img)
            self._enc_meta.configure(
                text=f"{os.path.basename(path)}\n{w} x {h}  —  capacity {cap:,} chars")
            self._update_enc_chars()
        except Exception as e:
            messagebox.showerror("Cannot Open Image", str(e))

    def _update_enc_chars(self):
        txt = self._enc_msg.get("1.0", "end-1c")
        n   = len(txt)
        lbl = f"{n:,} characters"
        fg  = TEXT3
        if self._enc_img:
            cap = ImageStego.capacity(self._enc_img)
            pct = (n / cap * 100) if cap else 0
            lbl += f"  —  {pct:.0f}% of capacity"
            fg  = GREEN if pct < 75 else ORANGE if pct < 100 else RED
        self._enc_char_var.set(lbl)

    def _toggle_enc_pw(self):
        if self._enc_aes.get():
            self._enc_pw_wrap.grid()
        else:
            self._enc_pw_wrap.grid_remove()

    def _clear_enc(self):
        self._enc_img = None
        self._enc_path = ""
        self._enc_prev.configure(image="", text="Click to select image")
        self._enc_prev.image = None
        self._enc_meta.configure(text="No image selected")
        self._enc_msg.delete("1.0", END)
        self._enc_char_var.set("0 characters")

    def _do_encode(self):
        if not self._enc_img:
            messagebox.showerror("No Image", "Select a cover image first."); return
        msg = self._enc_msg.get("1.0", "end-1c").strip()
        if not msg:
            messagebox.showerror("No Message", "Enter a message to encode."); return
        if self._enc_aes.get() and not self._enc_pw.get():
            messagebox.showerror("No Password", "Enter an encryption password."); return
        try:
            if self._enc_aes.get():
                result = ImageStego.encode_secure(self._enc_img, msg, self._enc_pw.get())
            else:
                result = ImageStego.encode(self._enc_img, msg)
        except Exception as e:
            messagebox.showerror("Encoding Error", str(e)); return
        base = os.path.splitext(os.path.basename(self._enc_path))[0]
        save = filedialog.asksaveasfilename(
            initialfile=f"{base}_encoded",
            filetypes=[("PNG Image", "*.png")],
            defaultextension=".png")
        if save:
            result.save(save)
            messagebox.showinfo("Saved",
                f"Image encoded{' and encrypted' if self._enc_aes.get() else ''} "
                f"successfully.\n{os.path.basename(save)}")

    # ── Decode ────────────────────────────────────────────────────────────────
    def _build_decode_tab(self, parent):
        self._dec_img = None

        body = Frame(parent, bg=BG)
        body.pack(fill=BOTH, expand=True, padx=PAD, pady=PAD)

        left = Frame(body, bg=BG, width=274)
        left.pack(side=LEFT, fill=Y)
        left.pack_propagate(False)

        self._section_label(left, "Encoded Image")
        pf, self._dec_prev = self._img_drop_zone(left)
        pf.pack(pady=(0, SP))
        self._dec_prev.bind("<Button-1>", lambda _: self._browse_dec())
        self._dec_meta = Label(left, text="No image selected",
                               font=FONT_CAPTION, bg=BG, fg=TEXT3,
                               anchor=W, justify=LEFT, wraplength=260)
        self._dec_meta.pack(anchor=W, pady=(0, SP))
        Btn(left, text="Select Image", command=self._browse_dec,
            style="ghost").pack(anchor=W)

        Frame(body, bg=SEP, width=1).pack(side=LEFT, fill=Y, padx=PAD, pady=4)

        right = Frame(body, bg=BG)
        right.pack(side=LEFT, fill=BOTH, expand=True)
        right.columnconfigure(0, weight=1)

        self._section_label(right, "Decoded Message", row=0)
        _, self._dec_result = self._text_area(right, height=7,
                                              editable=False, fg=GREEN, row=1)

        self._dec_encrypted = BooleanVar(value=False)
        dec_row = Frame(right, bg=BG)
        dec_row.grid(row=2, sticky=W, pady=(SP * 2, 0))
        Checkbutton(dec_row, text="Message is AES-256 Encrypted",
                    variable=self._dec_encrypted,
                    bg=BG, fg=TEXT, selectcolor=SURF2,
                    activebackground=BG, activeforeground=TEXT,
                    font=FONT_BODY, bd=0, highlightthickness=0,
                    command=self._toggle_dec_pw).pack(side=LEFT)

        self._dec_pw_wrap, self._dec_pw = self._pw_field(right, row=3)
        self._dec_pw_wrap.grid_remove()

        br = Frame(right, bg=BG)
        br.grid(row=4, sticky=W, pady=(SP * 2, 0))
        Btn(br, text="Copy", command=self._copy_dec, style="ghost").pack(
            side=LEFT, padx=(0, SP))
        Btn(br, text="Decode", command=self._do_decode,
            style="primary").pack(side=LEFT)

    def _browse_dec(self):
        p = filedialog.askopenfilename(
            filetypes=[("Images", "*.png *.jpg *.jpeg"), ("All Files", "*.*")])
        if p:
            try:
                self._dec_img = Image.open(p)
                self._set_preview(self._dec_prev, p)
                w, h = self._dec_img.size
                self._dec_meta.configure(text=f"{os.path.basename(p)}\n{w} x {h}")
            except Exception as e:
                messagebox.showerror("Cannot Open Image", str(e))

    def _toggle_dec_pw(self):
        if self._dec_encrypted.get():
            self._dec_pw_wrap.grid()
        else:
            self._dec_pw_wrap.grid_remove()

    def _do_decode(self):
        if not self._dec_img:
            messagebox.showerror("No Image", "Select an encoded image."); return
        pw = self._dec_pw.get() if self._dec_encrypted.get() else ""
        try:
            msg, was_enc = ImageStego.decode_auto(self._dec_img, pw)
        except Exception as e:
            messagebox.showerror("Decode Failed", str(e)); return
        self._dec_result.configure(state=NORMAL)
        self._dec_result.delete("1.0", END)
        self._dec_result.insert("1.0", msg)
        self._dec_result.configure(state=DISABLED)

    def _copy_dec(self):
        txt = self._dec_result.get("1.0", "end-1c")
        if txt:
            self.root.clipboard_clear()
            self.root.clipboard_append(txt)
            messagebox.showinfo("Copied", "Message copied to clipboard.")

    # ─────────────────────────────────────────────────────────────────────────
    # AUDIO
    # ─────────────────────────────────────────────────────────────────────────
    def _p_audio(self, parent):
        tabs = self._tab_bar(parent, ["Encode", "Decode"])
        self._build_audio_enc(tabs["Encode"])
        self._build_audio_dec(tabs["Decode"])

    def _build_audio_enc(self, parent):
        body = Frame(parent, bg=BG)
        body.pack(fill=BOTH, expand=True, padx=PAD + 8, pady=PAD)

        self._section_label(body, "Input WAV File")
        row = Frame(body, bg=BG)
        row.pack(fill=X, pady=(0, 4))
        self._au_enc_path = self._entry(row)
        self._au_enc_path.pack(side=LEFT, fill=X, expand=True, padx=(0, SP))

        def browse():
            p = filedialog.askopenfilename(
                filetypes=[("WAV Audio", "*.wav"), ("All Files", "*.*")])
            if p:
                self._au_enc_path.delete(0, END)
                self._au_enc_path.insert(0, p)
                try:
                    cap = AudioStego.capacity(p)
                    self._au_cap.configure(text=f"Capacity: approx. {cap:,} characters")
                except Exception:
                    pass

        Btn(row, text="Select", command=browse, style="ghost").pack(side=LEFT)
        self._au_cap = Label(body, text="", font=FONT_CAPTION, bg=BG, fg=TEXT3)
        self._au_cap.pack(anchor=W, pady=(0, SP))

        self._section_label(body, "Secret Message")
        _, self._au_enc_msg = self._text_area(body, height=6)

        self._section_label(body, "Output Path (leave blank to auto-name)")
        self._au_out = self._entry(body)
        Label(body, text="A '_encoded' suffix will be added automatically.",
              font=FONT_CAPTION, bg=BG, fg=TEXT3).pack(anchor=W, pady=(2, SP * 2))

        Btn(body, text="Encode into Audio", command=self._do_audio_enc,
            style="primary").pack(anchor=W)

    def _do_audio_enc(self):
        wav = self._au_enc_path.get().strip()
        if not wav or not os.path.exists(wav):
            messagebox.showerror("No File", "Select a valid WAV file."); return
        msg = self._au_enc_msg.get("1.0", "end-1c").strip()
        if not msg:
            messagebox.showerror("No Message", "Enter a message."); return
        out = self._au_out.get().strip() or os.path.splitext(wav)[0] + "_encoded.wav"
        try:
            AudioStego.encode(wav, msg, out)
            messagebox.showinfo("Saved", f"Audio encoded.\n{out}")
        except Exception as e:
            messagebox.showerror("Error", str(e))

    def _build_audio_dec(self, parent):
        body = Frame(parent, bg=BG)
        body.pack(fill=BOTH, expand=True, padx=PAD + 8, pady=PAD)

        self._section_label(body, "Encoded WAV File")
        row = Frame(body, bg=BG)
        row.pack(fill=X, pady=(0, SP))
        self._au_dec_path = self._entry(row)
        self._au_dec_path.pack(side=LEFT, fill=X, expand=True, padx=(0, SP))

        def browse():
            p = filedialog.askopenfilename(
                filetypes=[("WAV Audio", "*.wav"), ("All Files", "*.*")])
            if p:
                self._au_dec_path.delete(0, END)
                self._au_dec_path.insert(0, p)

        Btn(row, text="Select", command=browse, style="ghost").pack(side=LEFT)

        self._section_label(body, "Decoded Message")
        _, self._au_dec_result = self._text_area(body, height=8,
                                                  editable=False, fg=GREEN)
        br = Frame(body, bg=BG)
        br.pack(anchor=W, pady=(SP * 2, 0))
        Btn(br, text="Decode", command=self._do_audio_dec,
            style="primary").pack(side=LEFT, padx=(0, SP))
        Btn(br, text="Copy",
            command=lambda: self._copy_widget(self._au_dec_result),
            style="ghost").pack(side=LEFT)

    def _do_audio_dec(self):
        wav = self._au_dec_path.get().strip()
        if not wav or not os.path.exists(wav):
            messagebox.showerror("No File", "Select a valid WAV file."); return
        try:
            msg = AudioStego.decode(wav)
        except Exception as e:
            messagebox.showerror("Decode Failed", str(e)); return
        self._au_dec_result.configure(state=NORMAL)
        self._au_dec_result.delete("1.0", END)
        self._au_dec_result.insert("1.0", msg)
        self._au_dec_result.configure(state=DISABLED)

    def _copy_widget(self, widget):
        txt = widget.get("1.0", "end-1c")
        if txt:
            self.root.clipboard_clear()
            self.root.clipboard_append(txt)
            messagebox.showinfo("Copied", "Copied to clipboard.")

    # ─────────────────────────────────────────────────────────────────────────
    # QR CODE
    # ─────────────────────────────────────────────────────────────────────────
    def _p_qr(self, parent):
        if not HAS_QR:
            self._missing_dep(parent, "qrcode", "pip install 'qrcode[pil]'"); return

        body = Frame(parent, bg=BG)
        body.pack(fill=BOTH, expand=True, padx=PAD, pady=PAD)

        # Left
        left = Frame(body, bg=BG, width=380)
        left.pack(side=LEFT, fill=Y)
        left.pack_propagate(False)

        self._section_label(left, "QR Content")
        self._qr_content = self._entry(left)

        self._section_label(left, "Hidden Message")
        _, self._qr_msg = self._text_area(left, height=5)

        br = Frame(left, bg=BG)
        br.pack(anchor=W, pady=(SP * 2, 0))
        Btn(br, text="Preview", command=self._qr_preview,
            style="ghost").pack(side=LEFT, padx=(0, SP))
        Btn(br, text="Save QR with Hidden Message", command=self._qr_save,
            style="orange").pack(side=LEFT)

        Frame(body, bg=SEP, width=1).pack(side=LEFT, fill=Y, padx=PAD, pady=4)

        # Right
        right = Frame(body, bg=BG)
        right.pack(side=LEFT, fill=BOTH, expand=True)

        self._section_label(right, "Preview")
        self._qr_pf = Frame(right, bg=SURF1, width=234, height=234)
        self._qr_pf.pack(pady=(0, SP * 2))
        self._qr_pf.pack_propagate(False)
        self._qr_prev = Label(self._qr_pf, text="Preview will appear here",
                              font=FONT_CAPTION, bg=SURF1, fg=TEXT3)
        self._qr_prev.pack(expand=True)

        self._sep(right)
        self._section_label(right, "Decode Hidden Message from QR Image")
        dec_row = Frame(right, bg=BG)
        dec_row.pack(fill=X, pady=(0, SP))
        self._qr_dec_path = self._entry(dec_row)
        self._qr_dec_path.pack(side=LEFT, fill=X, expand=True, padx=(0, SP))

        def browse():
            p = filedialog.askopenfilename(
                filetypes=[("Images", "*.png *.jpg"), ("All Files", "*.*")])
            if p:
                self._qr_dec_path.delete(0, END)
                self._qr_dec_path.insert(0, p)

        Btn(dec_row, text="Select", command=browse, style="ghost").pack(side=LEFT)
        Btn(right, text="Decode", command=self._qr_decode,
            style="primary").pack(anchor=W, pady=(0, SP))
        self._qr_result_lbl = Label(right, text="", font=FONT_BODY,
                                    bg=BG, fg=GREEN, wraplength=320, justify=LEFT)
        self._qr_result_lbl.pack(anchor=W)

    def _qr_preview(self):
        content = self._qr_content.get().strip()
        if not content:
            messagebox.showerror("No Content", "Enter QR code content."); return
        try:
            img = QRStego.make_qr(content, size=232)
            tk_img = ImageTk.PhotoImage(img)
            self._qr_prev.configure(image=tk_img, text="")
            self._qr_prev.image = tk_img
        except Exception as e:
            messagebox.showerror("Error", str(e))

    def _qr_save(self):
        content = self._qr_content.get().strip()
        hidden  = self._qr_msg.get("1.0", "end-1c").strip()
        if not content or not hidden:
            messagebox.showerror("Missing Data", "Enter both QR content and hidden message."); return
        save = filedialog.asksaveasfilename(
            initialfile="qr_steganography",
            filetypes=[("PNG Image", "*.png")], defaultextension=".png")
        if save:
            try:
                QRStego.encode(content, hidden).save(save)
                messagebox.showinfo("Saved", f"QR with hidden message saved.\n{save}")
            except Exception as e:
                messagebox.showerror("Error", str(e))

    def _qr_decode(self):
        path = self._qr_dec_path.get().strip()
        if not path or not os.path.exists(path):
            messagebox.showerror("No File", "Select a QR image."); return
        try:
            msg = QRStego.decode(Image.open(path))
            self._qr_result_lbl.configure(text=f"Decoded: {msg}")
        except Exception as e:
            messagebox.showerror("Error", str(e))

    # ─────────────────────────────────────────────────────────────────────────
    # HEATMAP
    # ─────────────────────────────────────────────────────────────────────────
    def _p_heatmap(self, parent):
        self._hm_img = None
        self._hm_result = None

        top = Frame(parent, bg=BG)
        top.pack(fill=X, padx=PAD, pady=PAD)

        self._section_label(top, "Image")
        row = Frame(top, bg=BG)
        row.pack(fill=X, pady=(0, 4))
        self._hm_path = self._entry(row)
        self._hm_path.pack(side=LEFT, fill=X, expand=True, padx=(0, SP))

        def browse():
            p = filedialog.askopenfilename(
                filetypes=[("Images", "*.png *.jpg *.jpeg"), ("All Files", "*.*")])
            if p:
                self._hm_path.delete(0, END)
                self._hm_path.insert(0, p)
                self._hm_img = Image.open(p)
                cap = ImageStego.capacity(self._hm_img)
                self._hm_cap.configure(text=f"Capacity: {cap:,} characters")

        Btn(row, text="Select", command=browse, style="ghost").pack(side=LEFT)
        self._hm_cap = Label(top, text="", font=FONT_CAPTION, bg=BG, fg=TEXT3)
        self._hm_cap.pack(anchor=W, pady=(0, SP))

        opts = Frame(top, bg=BG)
        opts.pack(anchor=W, pady=(0, SP * 2))
        Label(opts, text="Characters encoded (0 = show full capacity):",
              font=FONT_BODY, bg=BG, fg=TEXT2).pack(side=LEFT, padx=(0, SP))
        self._hm_used = self._entry(opts)
        self._hm_used.insert(0, "0")
        self._hm_used.pack(side=LEFT)

        br = Frame(top, bg=BG)
        br.pack(anchor=W)
        Btn(br, text="Generate Heatmap", command=self._do_heatmap,
            style="primary").pack(side=LEFT, padx=(0, SP))
        Btn(br, text="Save", command=self._save_heatmap,
            style="ghost").pack(side=LEFT)

        Frame(parent, bg=SEP, height=1).pack(fill=X, padx=PAD)

        preview_wrap = Frame(parent, bg=SURF1)
        preview_wrap.pack(fill=BOTH, expand=True, padx=PAD, pady=SP * 2)
        self._hm_prev = Label(preview_wrap,
                              text="Select an image and click Generate Heatmap",
                              font=FONT_CALLOUT, bg=SURF1, fg=TEXT3)
        self._hm_prev.pack(expand=True)

    def _do_heatmap(self):
        if not self._hm_img:
            p = self._hm_path.get().strip()
            if not p or not os.path.exists(p):
                messagebox.showerror("No Image", "Select an image."); return
            self._hm_img = Image.open(p)
        try:
            used = int(self._hm_used.get() or "0")
        except ValueError:
            messagebox.showerror("Invalid Input", "Enter a valid integer."); return
        try:
            self._hm_result = HeatmapGen.generate(self._hm_img, used)
            w = self._hm_prev.winfo_width() or 680
            thumb = self._hm_result.copy()
            thumb.thumbnail((w - 20, 340), Image.Resampling.LANCZOS)
            tk_img = ImageTk.PhotoImage(thumb)
            self._hm_prev.configure(image=tk_img, text="")
            self._hm_prev.image = tk_img
        except Exception as e:
            messagebox.showerror("Error", str(e))

    def _save_heatmap(self):
        if not self._hm_result:
            messagebox.showerror("No Heatmap", "Generate a heatmap first."); return
        save = filedialog.asksaveasfilename(
            initialfile="heatmap",
            filetypes=[("PNG Image", "*.png")], defaultextension=".png")
        if save:
            self._hm_result.save(save)
            messagebox.showinfo("Saved", f"Heatmap saved.\n{save}")

    # ─────────────────────────────────────────────────────────────────────────
    # BATCH
    # ─────────────────────────────────────────────────────────────────────────
    def _p_batch(self, parent):
        self._batch_files = []
        body = Frame(parent, bg=BG)
        body.pack(fill=BOTH, expand=True, padx=PAD, pady=PAD)

        # Mode
        mode_row = Frame(body, bg=BG)
        mode_row.pack(fill=X, pady=(0, SP))
        Label(mode_row, text="Mode:", font=FONT_HEADLINE,
              bg=BG, fg=TEXT).pack(side=LEFT, padx=(0, SP * 2))
        self._batch_mode = StringVar(value="encode")
        for val, txt in [("encode", "Encode"), ("decode", "Decode")]:
            Radiobutton(mode_row, text=txt, variable=self._batch_mode, value=val,
                        bg=BG, fg=TEXT, selectcolor=SURF2,
                        activebackground=BG, font=FONT_BODY).pack(side=LEFT, padx=(0, SP))

        # Two columns
        cols = Frame(body, bg=BG)
        cols.pack(fill=BOTH, expand=True)

        left = Frame(cols, bg=BG, width=300)
        left.pack(side=LEFT, fill=Y)
        left.pack_propagate(False)

        self._section_label(left, "Images")
        btn_row = Frame(left, bg=BG)
        btn_row.pack(fill=X, pady=(0, SP))
        Btn(btn_row, text="Add Images", command=self._batch_browse,
            style="ghost").pack(side=LEFT, padx=(0, SP))
        Btn(btn_row, text="Clear", command=self._batch_clear,
            style="ghost").pack(side=LEFT)

        lb_wrap = Frame(left, bg=SURF1)
        lb_wrap.pack(fill=X, pady=(0, SP))
        ysb = Scrollbar(lb_wrap, orient=VERTICAL)
        ysb.pack(side=RIGHT, fill=Y)
        self._batch_lb = Listbox(lb_wrap, bg=SURF1, fg=TEXT2,
                                  selectbackground=ACCENT, relief="flat",
                                  font=FONT_CALLOUT, height=7,
                                  yscrollcommand=ysb.set, bd=0,
                                  highlightthickness=0)
        self._batch_lb.pack(fill=X, expand=True)
        ysb.configure(command=self._batch_lb.yview)
        self._batch_count = Label(left, text="0 files", font=FONT_CAPTION,
                                   bg=BG, fg=TEXT3)
        self._batch_count.pack(anchor=W)

        self._section_label(left, "Output Directory")
        out_row = Frame(left, bg=BG)
        out_row.pack(fill=X)
        self._batch_out = self._entry(out_row)
        self._batch_out.pack(side=LEFT, fill=X, expand=True, padx=(0, SP))
        Btn(out_row, text="Select",
            command=lambda: (self._batch_out.delete(0, END),
                             self._batch_out.insert(0, filedialog.askdirectory() or "")),
            style="ghost").pack(side=LEFT)

        Frame(cols, bg=SEP, width=1).pack(side=LEFT, fill=Y, padx=PAD)

        right = Frame(cols, bg=BG)
        right.pack(side=LEFT, fill=BOTH, expand=True)

        self._section_label(right, "Message (Encode mode)")
        _, self._batch_msg = self._text_area(right, height=4)

        self._batch_aes = BooleanVar(value=False)
        Checkbutton(right, text="AES-256-GCM Encryption",
                    variable=self._batch_aes,
                    bg=BG, fg=TEXT, selectcolor=SURF2,
                    activebackground=BG, activeforeground=TEXT,
                    font=FONT_BODY, bd=0, highlightthickness=0,
                    command=self._toggle_batch_pw).pack(anchor=W, pady=(SP, 0))

        self._batch_pw_wrap, self._batch_pw = self._pw_field(right)
        self._batch_pw_wrap.pack_forget()

        self._batch_prog = ProgressBar(right)
        self._batch_prog.pack(fill=X, pady=(SP, 4))
        self._batch_prog_lbl = Label(right, text="Ready", font=FONT_CAPTION,
                                      bg=BG, fg=TEXT3)
        self._batch_prog_lbl.pack(anchor=W)

        Btn(right, text="Run Batch", command=self._run_batch,
            style="orange").pack(anchor=W, pady=(SP * 2, SP))

        Frame(right, bg=SEP, height=1).pack(fill=X, pady=(0, SP))
        Label(right, text="RESULTS", font=FONT_CAPTION,
              bg=BG, fg=TEXT3).pack(anchor=W, pady=(0, 4))
        res_wrap = Frame(right, bg=SURF1)
        res_wrap.pack(fill=BOTH, expand=True)
        res_sb = Scrollbar(res_wrap, orient=VERTICAL)
        res_sb.pack(side=RIGHT, fill=Y)
        self._batch_results = Text(res_wrap, bg=SURF1, fg=TEXT2,
                                    relief="flat", bd=0, font=FONT_MONO,
                                    height=6, state=DISABLED,
                                    yscrollcommand=res_sb.set,
                                    padx=10, pady=8, highlightthickness=0)
        self._batch_results.pack(fill=BOTH, expand=True)
        res_sb.configure(command=self._batch_results.yview)

    def _toggle_batch_pw(self):
        if self._batch_aes.get():
            self._batch_pw_wrap.pack(fill=X, pady=(4, SP), before=self._batch_prog)
        else:
            self._batch_pw_wrap.pack_forget()

    def _batch_browse(self):
        files = filedialog.askopenfilenames(
            filetypes=[("Images", "*.png *.jpg *.jpeg"), ("All Files", "*.*")])
        self._batch_files.extend(files)
        self._batch_lb.delete(0, END)
        for f in self._batch_files:
            self._batch_lb.insert(END, os.path.basename(f))
        self._batch_count.configure(text=f"{len(self._batch_files)} files")

    def _batch_clear(self):
        self._batch_files.clear()
        self._batch_lb.delete(0, END)
        self._batch_count.configure(text="0 files")

    def _run_batch(self):
        if not self._batch_files:
            messagebox.showerror("No Files", "Add images first."); return
        mode    = self._batch_mode.get()
        out_dir = self._batch_out.get().strip()
        encrypt = self._batch_aes.get()
        pw      = self._batch_pw.get()
        msg     = self._batch_msg.get("1.0", "end-1c").strip()
        if mode == "encode":
            if not msg:
                messagebox.showerror("No Message", "Enter a message."); return
            if not out_dir:
                messagebox.showerror("No Output", "Select an output directory."); return
            if encrypt and not pw:
                messagebox.showerror("No Password", "Enter an encryption password."); return
        self._batch_results.configure(state=NORMAL)
        self._batch_results.delete("1.0", END)
        self._batch_results.configure(state=DISABLED)
        self._batch_prog.set(0)
        threading.Thread(
            target=self._batch_worker,
            args=(list(self._batch_files), mode, out_dir, msg, encrypt, pw),
            daemon=True,
        ).start()

    def _batch_worker(self, files, mode, out_dir, msg, encrypt, pw):
        total = len(files)
        for i, path in enumerate(files):
            try:
                img = Image.open(path)
                if mode == "encode":
                    res = (ImageStego.encode_secure(img, msg, pw)
                           if encrypt else ImageStego.encode(img, msg))
                    base = os.path.splitext(os.path.basename(path))[0]
                    out  = os.path.join(out_dir, f"{base}_encoded.png")
                    res.save(out)
                    status = f"OK  {os.path.basename(path)} -> {os.path.basename(out)}"
                else:
                    decoded, was_enc = ImageStego.decode_auto(img, pw)
                    preview = decoded[:72] + "..." if len(decoded) > 72 else decoded
                    status  = f"OK  {os.path.basename(path)}: {preview}"
            except Exception as e:
                status = f"ERR {os.path.basename(path)}: {e}"
            pct = (i + 1) / total * 100
            self.root.after(0, lambda p=pct, s=status, d=i+1:
                            self._update_batch(p, s, d, total))
        self.root.after(0, lambda: messagebox.showinfo(
            "Batch Complete", f"Processed {total} file(s)."))

    def _update_batch(self, pct, status, done, total):
        self._batch_prog.set(pct)
        self._batch_prog_lbl.configure(text=f"{done} / {total} processed")
        self._batch_results.configure(state=NORMAL)
        self._batch_results.insert(END, status + "\n")
        self._batch_results.see(END)
        self._batch_results.configure(state=DISABLED)

    # ─────────────────────────────────────────────────────────────────────────
    # REPORT
    # ─────────────────────────────────────────────────────────────────────────
    def _p_report(self, parent):
        self._rep_img   = None
        self._rep_path  = ""
        body = Frame(parent, bg=BG)
        body.pack(fill=BOTH, expand=True, padx=PAD + 8, pady=PAD)

        self._section_label(body, "Image")
        row = Frame(body, bg=BG)
        row.pack(fill=X, pady=(0, 4))
        self._rep_path_entry = self._entry(row)
        self._rep_path_entry.pack(side=LEFT, fill=X, expand=True, padx=(0, SP))

        def browse():
            p = filedialog.askopenfilename(
                filetypes=[("Images", "*.png *.jpg *.jpeg"), ("All Files", "*.*")])
            if p:
                self._rep_path_entry.delete(0, END)
                self._rep_path_entry.insert(0, p)
                self._rep_img   = Image.open(p)
                self._rep_path  = p
                w, h = self._rep_img.size
                cap = ImageStego.capacity(self._rep_img)
                self._rep_meta.configure(
                    text=f"{os.path.basename(p)}  —  {w} x {h}  —  capacity {cap:,} chars")

        Btn(row, text="Select", command=browse, style="ghost").pack(side=LEFT)
        self._rep_meta = Label(body, text="", font=FONT_CAPTION, bg=BG, fg=TEXT3)
        self._rep_meta.pack(anchor=W, pady=(0, SP * 2))

        chars_row = Frame(body, bg=BG)
        chars_row.pack(fill=X, pady=(0, SP))
        Label(chars_row, text="Characters encoded (0 = capacity analysis only):",
              font=FONT_BODY, bg=BG, fg=TEXT2).pack(side=LEFT, padx=(0, SP))
        self._rep_used = self._entry(chars_row)
        self._rep_used.insert(0, "0")
        self._rep_used.pack(side=LEFT)

        Btn(body, text="Auto-detect from Image",
            command=self._rep_auto_detect, style="ghost").pack(anchor=W, pady=(0, SP * 2))

        fmt_row = Frame(body, bg=BG)
        fmt_row.pack(fill=X, pady=(0, SP * 2))
        Label(fmt_row, text="Format:", font=FONT_HEADLINE,
              bg=BG, fg=TEXT).pack(side=LEFT, padx=(0, SP * 2))
        self._rep_fmt = StringVar(value="txt")
        for val, lbl in [("txt", "Plain Text"), ("pdf", "PDF")]:
            state = NORMAL if (val == "txt" or HAS_PDF) else DISABLED
            fg    = TEXT if (val == "txt" or HAS_PDF) else TEXT3
            Radiobutton(fmt_row, text=lbl, variable=self._rep_fmt, value=val,
                        bg=BG, fg=fg, selectcolor=SURF2,
                        activebackground=BG, font=FONT_BODY,
                        state=state).pack(side=LEFT, padx=(0, SP))

        Btn(body, text="Generate and Save Report", command=self._do_report,
            style="danger").pack(anchor=W, pady=(0, SP * 2))

        Frame(body, bg=SEP, height=1).pack(fill=X, pady=(0, SP))
        Label(body, text="PREVIEW", font=FONT_CAPTION, bg=BG, fg=TEXT3).pack(
            anchor=W, pady=(0, 4))
        _, self._rep_prev = self._text_area(body, height=10,
                                             editable=False, fg=TEXT2)

    def _rep_auto_detect(self):
        if not self._rep_img:
            messagebox.showerror("No Image", "Select an image first."); return
        try:
            msg = ImageStego.decode(self._rep_img)
            self._rep_used.delete(0, END)
            self._rep_used.insert(0, str(len(msg)))
            messagebox.showinfo("Detected", f"Found {len(msg):,} chars hidden in image.")
        except Exception:
            messagebox.showinfo("Not Found", "No hidden message detected. Usage is 0.")
            self._rep_used.delete(0, END)
            self._rep_used.insert(0, "0")

    def _do_report(self):
        if not self._rep_img:
            messagebox.showerror("No Image", "Select an image."); return
        try:
            used = int(self._rep_used.get() or "0")
        except ValueError:
            messagebox.showerror("Invalid Input", "Enter a valid integer."); return
        fmt = self._rep_fmt.get()
        ext = ".pdf" if fmt == "pdf" else ".txt"
        base = os.path.splitext(os.path.basename(self._rep_path))[0]
        save = filedialog.asksaveasfilename(
            initialfile=f"report_{base}",
            filetypes=[("PDF", "*.pdf") if fmt == "pdf" else ("Text", "*.txt")],
            defaultextension=ext)
        if not save:
            return
        try:
            if fmt == "pdf":
                ReportGen.pdf(self._rep_path, self._rep_img, used, save)
            else:
                ReportGen.txt(self._rep_path, self._rep_img, used, save)
            if fmt == "txt":
                with open(save, encoding="utf-8") as f:
                    content = f.read()
                self._rep_prev.configure(state=NORMAL)
                self._rep_prev.delete("1.0", END)
                self._rep_prev.insert("1.0", content)
                self._rep_prev.configure(state=DISABLED)
            messagebox.showinfo("Saved", f"Report saved.\n{save}")
        except Exception as e:
            messagebox.showerror("Error", str(e))

    # ─────────────────────────────────────────────────────────────────────────
    # CLI GUIDE
    # ─────────────────────────────────────────────────────────────────────────
    def _p_cli(self, parent):
        hdr = Frame(parent, bg=BG)
        hdr.pack(fill=X, padx=PAD, pady=(PAD, SP))
        Label(hdr, text="Covert  —  Command-Line Interface", font=FONT_TITLE2,
              bg=BG, fg=TEXT).pack(side=LEFT)
        Btn(hdr, text="Copy All", command=self._cli_copy,
            style="ghost").pack(side=RIGHT)

        self._sep(parent)

        outer = Frame(parent, bg=SURF1)
        outer.pack(fill=BOTH, expand=True, padx=PAD, pady=(0, PAD))
        ysb = Scrollbar(outer, orient=VERTICAL)
        ysb.pack(side=RIGHT, fill=Y)
        self._cli_txt = Text(outer, bg=SURF1, fg=TEXT, insertbackground=ACCENT,
                              relief="flat", bd=0, font=FONT_MONO,
                              padx=PAD, pady=14, state=DISABLED,
                              yscrollcommand=ysb.set, highlightthickness=0)
        self._cli_txt.pack(fill=BOTH, expand=True)
        ysb.configure(command=self._cli_txt.yview)
        self._cli_txt.configure(state=NORMAL)
        self._cli_txt.insert("1.0", CLI_HELP)
        self._cli_txt.configure(state=DISABLED)

    def _cli_copy(self):
        self.root.clipboard_clear()
        self.root.clipboard_append(CLI_HELP)
        messagebox.showinfo("Copied", "All CLI commands copied to clipboard.")

    # ── Shared helpers ────────────────────────────────────────────────────────
    def _missing_dep(self, parent, pkg, cmd):
        f = Frame(parent, bg=BG)
        f.pack(expand=True)
        Label(f, text=f"Missing package: {pkg}", font=FONT_TITLE3,
              bg=BG, fg=ORANGE).pack(pady=(PAD * 2, SP))
        Label(f, text=f"Install with:", font=FONT_BODY, bg=BG, fg=TEXT2).pack()
        Label(f, text=cmd, font=FONT_MONO, bg=SURF1, fg=ACCENT,
              padx=16, pady=10).pack(pady=(SP, 0))


# ── CLI help text ─────────────────────────────────────────────────────────────
CLI_HELP = """\
Covert — CLI Reference
Author: Ankush Rawat
═══════════════════════════════════════════════════════════════

SETUP
──────────────────────────────────────────────────────────────
  cd image_steganography
  source venv/bin/activate         # macOS / Linux
  venv\\Scripts\\activate.bat        # Windows

  python app.py <subcommand> [options]


IMAGE STEGANOGRAPHY
──────────────────────────────────────────────────────────────
  # Encode a message
  python app.py encode \\
      --image   photo.png \\
      --message "my secret text" \\
      --output  encoded.png

  # Encode with AES-256-GCM encryption
  python app.py encode \\
      --image   photo.png \\
      --message "my secret text" \\
      --output  encoded.png \\
      --encrypt \\
      --password "strong-password-here"

  # Decode
  python app.py decode --image encoded.png

  # Decode encrypted
  python app.py decode \\
      --image    encoded.png \\
      --password "strong-password-here"


AUDIO STEGANOGRAPHY (WAV)
──────────────────────────────────────────────────────────────
  python app.py audio-encode \\
      --wav     audio.wav \\
      --message "hidden text" \\
      --output  audio_out.wav

  python app.py audio-decode --wav audio_out.wav


QR CODE STEGANOGRAPHY
──────────────────────────────────────────────────────────────
  python app.py qr-encode \\
      --content "https://example.com" \\
      --message "hidden note" \\
      --output  qr.png

  python app.py decode --image qr.png


HEATMAP
──────────────────────────────────────────────────────────────
  python app.py heatmap \\
      --image  photo.png \\
      --used   150 \\
      --output heatmap.png


REPORT
──────────────────────────────────────────────────────────────
  python app.py report \\
      --image  encoded.png \\
      --used   150 \\
      --format txt \\
      --output report.txt

  python app.py report \\
      --image  encoded.png \\
      --used   150 \\
      --format pdf \\
      --output report.pdf


SUBCOMMANDS
──────────────────────────────────────────────────────────────
  encode          Embed text in image
  decode          Extract text from image
  audio-encode    Embed text in WAV audio
  audio-decode    Extract text from WAV audio
  qr-encode       Create QR with hidden message
  heatmap         Generate capacity heatmap
  report          Export analysis report
"""


# ── CLI mode ──────────────────────────────────────────────────────────────────
_CLI_CMDS = {"encode", "decode", "audio-encode", "audio-decode",
             "qr-encode", "heatmap", "report"}

def cli_main():
    ap = argparse.ArgumentParser(description="Covert CLI")
    sub = ap.add_subparsers(dest="cmd", required=True)

    p = sub.add_parser("encode")
    p.add_argument("--image",    required=True)
    p.add_argument("--message",  required=True)
    p.add_argument("--output",   required=True)
    p.add_argument("--encrypt",  action="store_true")
    p.add_argument("--password", default="")

    p = sub.add_parser("decode")
    p.add_argument("--image",    required=True)
    p.add_argument("--password", default="")

    p = sub.add_parser("audio-encode")
    p.add_argument("--wav",      required=True)
    p.add_argument("--message",  required=True)
    p.add_argument("--output",   required=True)

    p = sub.add_parser("audio-decode")
    p.add_argument("--wav",      required=True)

    p = sub.add_parser("qr-encode")
    p.add_argument("--content",  required=True)
    p.add_argument("--message",  required=True)
    p.add_argument("--output",   required=True)

    p = sub.add_parser("heatmap")
    p.add_argument("--image",    required=True)
    p.add_argument("--used",     type=int, default=0)
    p.add_argument("--output",   required=True)

    p = sub.add_parser("report")
    p.add_argument("--image",    required=True)
    p.add_argument("--used",     type=int, default=0)
    p.add_argument("--format",   choices=["txt", "pdf"], default="txt")
    p.add_argument("--output",   required=True)

    args = ap.parse_args()

    if args.cmd == "encode":
        img = Image.open(args.image)
        res = (ImageStego.encode_secure(img, args.message, args.password)
               if args.encrypt else ImageStego.encode(img, args.message))
        res.save(args.output)
        print(f"Encoded -> {args.output}")

    elif args.cmd == "decode":
        img = Image.open(args.image)
        msg, enc = ImageStego.decode_auto(img, args.password)
        print(f"{'[ENCRYPTED] ' if enc else ''}Decoded: {msg}")

    elif args.cmd == "audio-encode":
        AudioStego.encode(args.wav, args.message, args.output)
        print(f"Audio encoded -> {args.output}")

    elif args.cmd == "audio-decode":
        print(f"Decoded: {AudioStego.decode(args.wav)}")

    elif args.cmd == "qr-encode":
        QRStego.encode(args.content, args.message).save(args.output)
        print(f"QR encoded -> {args.output}")

    elif args.cmd == "heatmap":
        HeatmapGen.generate(Image.open(args.image), args.used).save(args.output)
        print(f"Heatmap -> {args.output}")

    elif args.cmd == "report":
        img = Image.open(args.image)
        if args.format == "pdf":
            ReportGen.pdf(args.image, img, args.used, args.output)
        else:
            ReportGen.txt(args.image, img, args.used, args.output)
        print(f"Report ({args.format.upper()}) -> {args.output}")


# ── Entry ──────────────────────────────────────────────────────────────────────
if __name__ == "__main__":
    if len(sys.argv) > 1 and sys.argv[1] in _CLI_CMDS:
        cli_main()
    else:
        root = _RootClass()
        CipherEmbedApp(root)
        root.mainloop()
