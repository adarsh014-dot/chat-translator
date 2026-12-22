"""Chat Translator - two-way translator for Telegram bot chats.

Uses the public Google Translate endpoint. It gives natural translations,
but slang and very short replies can still be imperfect.

Features:
- Translate your message to the other person's language and copy it.
- Paste their reply and translate it to your language.
- Swap languages, choose from many languages, and remember the last choice.
- Copy and clear buttons for every box.
- Translation history (last 20) with copy buttons.
- Translation runs in a background thread, so the window does not freeze.
"""

import json
import os
import queue
import threading
import time
import urllib.parse
import urllib.request
import tkinter as tk
from tkinter import ttk, messagebox

UA = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
      "(KHTML, like Gecko) Chrome/120 Safari/537.36")

LANGUAGES = [
    ("Russian", "ru"),
    ("Ukrainian", "uk"),
    ("Indonesian", "id"),
    ("Persian / Farsi", "fa"),
    ("English", "en"),
    ("Hindi", "hi"),
    ("Arabic", "ar"),
    ("Spanish", "es"),
    ("French", "fr"),
    ("German", "de"),
    ("Turkish", "tr"),
    ("Portuguese", "pt"),
    ("Chinese", "zh-CN"),
    ("Japanese", "ja"),
    ("Korean", "ko"),
    ("Italian", "it"),
    ("Dutch", "nl"),
    ("Polish", "pl"),
    ("Vietnamese", "vi"),
    ("Thai", "th"),
    ("Bengali", "bn"),
    ("Tamil", "ta"),
    ("Telugu", "te"),
    ("Marathi", "mr"),
    ("Malay", "ms"),
    ("Swedish", "sv"),
    ("Norwegian", "no"),
    ("Danish", "da"),
    ("Finnish", "fi"),
    ("Czech", "cs"),
    ("Greek", "el"),
    ("Hebrew", "he"),
    ("Romanian", "ro"),
    ("Hungarian", "hu"),
    ("Swahili", "sw"),
    ("Urdu", "ur"),
    ("Tagalog", "tl"),
]

LANG_NAMES = {
    "en": "English", "ru": "Russian", "uk": "Ukrainian", "id": "Indonesian",
    "fa": "Persian", "hi": "Hindi", "ar": "Arabic", "es": "Spanish",
    "fr": "French", "de": "German", "tr": "Turkish", "pt": "Portuguese",
    "zh-CN": "Chinese", "ja": "Japanese", "ko": "Korean", "it": "Italian",
    "nl": "Dutch", "pl": "Polish", "vi": "Vietnamese", "th": "Thai",
    "bn": "Bengali", "ta": "Tamil", "te": "Telugu", "mr": "Marathi",
    "ms": "Malay", "sv": "Swedish", "no": "Norwegian", "da": "Danish",
    "fi": "Finnish", "cs": "Czech", "el": "Greek", "he": "Hebrew",
    "ro": "Romanian", "hu": "Hungarian", "sw": "Swahili", "ur": "Urdu",
    "tl": "Tagalog",
}

HISTORY_LIMIT = 20
STATE_DIR = os.path.join(os.environ.get("APPDATA") or os.path.expanduser("~"),
                         "ChatTranslator")
STATE_FILE = os.path.join(STATE_DIR, "state.json")


def lang_name(code):
    """Return a readable name for a language code (best effort)."""
    if not code:
        return ""
    if code in LANG_NAMES:
        return LANG_NAMES[code]
    low = code.lower()
    for key, name in LANG_NAMES.items():
        if key.lower() == low or key.lower().split("-")[0] == low.split("-")[0]:
            return name
    return code


def load_state():
    try:
        with open(STATE_FILE, "r", encoding="utf-8") as fh:
            data = json.load(fh)
        return data if isinstance(data, dict) else {}
    except (OSError, ValueError):
        return {}


def save_state(state):
    try:
        os.makedirs(STATE_DIR, exist_ok=True)
        with open(STATE_FILE, "w", encoding="utf-8") as fh:
            json.dump(state, fh, ensure_ascii=False, indent=2)
    except OSError:
        pass


def translate(text, target):
    """Translate text to target language. Returns (translated_text, detected_lang)."""
    text = text.strip()
    if not text:
        return "", ""
    url = ("https://clients5.google.com/translate_a/t?client=dict-chrome-ex"
           "&sl=auto&tl=" + urllib.parse.quote(target) +
           "&q=" + urllib.parse.quote(text, safe=""))
    req = urllib.request.Request(url, headers={"User-Agent": UA})
    with urllib.request.urlopen(req, timeout=15) as resp:
        data = json.loads(resp.read().decode("utf-8"))

    if isinstance(data, list) and data:
        first = data[0]
        if isinstance(first, list):
            parts = []
            detected = ""
            for item in data:
                if isinstance(item, list) and item:
                    if isinstance(item[0], str):
                        parts.append(item[0])
                    if len(item) > 1 and isinstance(item[1], str) and not detected:
                        detected = item[1]
            return "".join(parts).strip(), detected
        if isinstance(first, str):
            return "".join(x for x in data if isinstance(x, str)).strip(), ""
    raise ValueError("Unexpected translation response")


class TranslatorApp:
    def __init__(self, root):
        self.root = root
        self.state = load_state()
        saved_langs = self.state.get("languages", {})
        saved_history = self.state.get("history", [])
        self.history = [h for h in saved_history if isinstance(h, dict)][:HISTORY_LIMIT]
        self.busy = False
        self.history_window = None
        self.msg_queue = queue.Queue()

        root.title("Chat Translator - Telegram bots")
        root.geometry("840x860")
        root.minsize(720, 720)
        root.configure(bg="#15171c")

        style = ttk.Style(root)
        try:
            style.theme_use("clam")
        except tk.TclError:
            pass
        style.configure("TFrame", background="#15171c")
        style.configure("TLabel", background="#15171c", foreground="#e8e8ee", font=("Segoe UI", 10))
        style.configure("Hint.TLabel", foreground="#9aa0ad", font=("Segoe UI", 9))
        style.configure("Title.TLabel", foreground="#ffffff", font=("Segoe UI Semibold", 16))
        style.configure("TButton", font=("Segoe UI", 10), padding=(10, 6))
        style.configure("Accent.TButton", font=("Segoe UI Semibold", 10), padding=(10, 6))
        style.configure("TCombobox", padding=4)
        style.configure("TLabelframe", background="#15171c", foreground="#e8e8ee")
        style.configure("TLabelframe.Label", background="#15171c", foreground="#e8e8ee",
                        font=("Segoe UI Semibold", 10))

        outer = ttk.Frame(root, padding=16)
        outer.pack(fill="both", expand=True)

        ttk.Label(outer, text="Chat Translator", style="Title.TLabel").pack(anchor="w")
        ttk.Label(outer,
                  text="Type in your language, send the translation, then paste their reply to read it in your language.",
                  style="Hint.TLabel").pack(anchor="w", pady=(2, 10))

        # ---------- language bar ----------
        bar = ttk.Frame(outer)
        bar.pack(fill="x", pady=(0, 10))
        ttk.Label(bar, text="I write in:").pack(side="left")
        self.my_lang_var = tk.StringVar(value=self._valid_lang(saved_langs.get("my"), "English"))
        self.my_box = ttk.Combobox(bar, textvariable=self.my_lang_var, state="readonly",
                                   values=[x[0] for x in LANGUAGES], width=15)
        self.my_box.pack(side="left", padx=(6, 0))
        self.my_box.bind("<<ComboboxSelected>>", self.on_langs_changed)

        ttk.Button(bar, text="\u21c4 Swap", width=8,
                   command=self.swap_languages).pack(side="left", padx=8)

        ttk.Label(bar, text="They write in:").pack(side="left")
        self.lang_var = tk.StringVar(value=self._valid_lang(saved_langs.get("their"), "Russian"))
        self.lang_box = ttk.Combobox(bar, textvariable=self.lang_var, state="readonly",
                                     values=[x[0] for x in LANGUAGES], width=15)
        self.lang_box.pack(side="left", padx=(6, 0))
        self.lang_box.bind("<<ComboboxSelected>>", self.on_langs_changed)

        # ---------- section 1: outgoing message ----------
        self.box1 = ttk.LabelFrame(outer, text=" 1. Your message ", padding=10)
        self.box1.pack(fill="both", expand=True, pady=(0, 10))
        self.out_in = tk.Text(self.box1, height=4, wrap="word", font=("Segoe UI", 11),
                              bg="#20232b", fg="#ffffff", insertbackground="white",
                              relief="flat", padx=8, pady=6)
        self.out_in.pack(fill="both", expand=True)
        self.out_in.bind("<Control-Return>", self.on_send_translate)

        row1 = ttk.Frame(self.box1)
        row1.pack(fill="x", pady=(8, 6))
        self.send_btn = ttk.Button(row1, text="Translate & Copy", style="Accent.TButton",
                                   command=self.send_translate)
        self.send_btn.pack(side="left")
        ttk.Button(row1, text="Copy", command=lambda: self.copy_widget(self.out_in, "Message")).pack(side="left", padx=(8, 0))
        ttk.Button(row1, text="Clear", command=lambda: self.clear_widget(self.out_in)).pack(side="left", padx=(6, 0))
        ttk.Label(row1, text="Ctrl+Enter", style="Hint.TLabel").pack(side="left", padx=(8, 0))

        out_head = ttk.Frame(self.box1)
        out_head.pack(fill="x")
        ttk.Label(out_head, text="Send this:", style="Hint.TLabel").pack(side="left")
        ttk.Button(out_head, text="Clear", command=lambda: self.clear_widget(self.out_out, True)).pack(side="right")
        ttk.Button(out_head, text="Copy", command=lambda: self.copy_widget(self.out_out, "Translation")).pack(side="right", padx=(0, 6))
        self.out_out = tk.Text(self.box1, height=3, wrap="word", font=("Segoe UI", 12),
                               bg="#20232b", fg="#8fe3a8", relief="flat",
                               padx=8, pady=6, state="disabled")
        self.out_out.pack(fill="both", expand=True, pady=(2, 0))

        # ---------- section 2: incoming reply ----------
        self.box2 = ttk.LabelFrame(outer, text=" 2. Their reply (any language) ", padding=10)
        self.box2.pack(fill="both", expand=True, pady=(0, 10))
        self.reply_in = tk.Text(self.box2, height=4, wrap="word", font=("Segoe UI", 11),
                                bg="#20232b", fg="#ffffff", insertbackground="white",
                                relief="flat", padx=8, pady=6)
        self.reply_in.pack(fill="both", expand=True)
        self.reply_in.bind("<Control-Return>", self.on_reply_translate)

        row2 = ttk.Frame(self.box2)
        row2.pack(fill="x", pady=(8, 6))
        ttk.Button(row2, text="Paste & Translate", command=self.paste_reply).pack(side="left")
        self.reply_btn = ttk.Button(row2, text="Translate reply & Copy", style="Accent.TButton",
                                    command=self.reply_translate)
        self.reply_btn.pack(side="left", padx=(8, 0))
        ttk.Button(row2, text="Copy", command=lambda: self.copy_widget(self.reply_in, "Reply")).pack(side="left", padx=(8, 0))
        ttk.Button(row2, text="Clear", command=lambda: self.clear_widget(self.reply_in)).pack(side="left", padx=(6, 0))
        ttk.Label(row2, text="Ctrl+Enter", style="Hint.TLabel").pack(side="left", padx=(8, 0))

        reply_head = ttk.Frame(self.box2)
        reply_head.pack(fill="x")
        self.reply_out_label = ttk.Label(reply_head, text="Read it in English:", style="Hint.TLabel")
        self.reply_out_label.pack(side="left")
        ttk.Button(reply_head, text="Clear", command=lambda: self.clear_widget(self.reply_out, True)).pack(side="right")
        ttk.Button(reply_head, text="Copy", command=lambda: self.copy_widget(self.reply_out, "Translation")).pack(side="right", padx=(0, 6))
        self.reply_out = tk.Text(self.box2, height=3, wrap="word", font=("Segoe UI", 12),
                                 bg="#20232b", fg="#8fe3a8", relief="flat",
                                 padx=8, pady=6, state="disabled")
        self.reply_out.pack(fill="both", expand=True, pady=(2, 0))

        # ---------- status row ----------
        status_row = ttk.Frame(outer)
        status_row.pack(fill="x")
        self.status = ttk.Label(status_row, text="Ready. Translation is copied automatically.",
                                style="Hint.TLabel")
        self.status.pack(side="left")
        ttk.Button(status_row, text="History", command=self.open_history).pack(side="right")

        self.update_labels()
        self.out_in.focus_set()
        self.root.after(100, self._poll_queue)

    # ---------- language helpers ----------
    @staticmethod
    def _valid_lang(value, fallback):
        names = [x[0] for x in LANGUAGES]
        return value if value in names else fallback

    def lang_code(self, display):
        for name, code in LANGUAGES:
            if name == display:
                return code
        return "en"

    def my_code(self):
        return self.lang_code(self.my_lang_var.get())

    def target_code(self):
        return self.lang_code(self.lang_var.get())

    def update_labels(self, event=None):
        my = self.my_lang_var.get()
        their = self.lang_var.get()
        self.box1.configure(text=" 1. Your message (%s) " % my)
        self.send_btn.configure(text="Translate to %s & Copy" % their)
        self.reply_btn.configure(text="Translate reply to %s & Copy" % my)
        self.reply_out_label.configure(text="Read it in %s:" % my)
        self.save_state()

    def on_langs_changed(self, event=None):
        self.update_labels()

    def swap_languages(self):
        my = self.my_lang_var.get()
        their = self.lang_var.get()
        self.my_lang_var.set(their)
        self.lang_var.set(my)
        self.update_labels()
        self.status.configure(text="Swapped: you write in %s, they write in %s." % (their, my))

    # ---------- widget helpers ----------
    @staticmethod
    def get_text(widget):
        return widget.get("1.0", "end").strip()

    @staticmethod
    def set_output(widget, text):
        widget.configure(state="normal")
        widget.delete("1.0", "end")
        widget.insert("1.0", text)
        widget.configure(state="disabled")

    def copy_to_clipboard(self, text):
        self.root.clipboard_clear()
        self.root.clipboard_append(text)
        self.root.update()

    def copy_widget(self, widget, label):
        text = self.get_text(widget)
        if not text:
            self.status.configure(text="Nothing to copy.")
            return
        self.copy_to_clipboard(text)
        self.status.configure(text="%s copied to clipboard." % label)

    def clear_widget(self, widget, is_output=False):
        if is_output:
            self.set_output(widget, "")
        else:
            widget.delete("1.0", "end")
            widget.focus_set()
        self.status.configure(text="Cleared.")

    def set_busy(self, busy):
        state = ["disabled"] if busy else ["!disabled"]
        self.send_btn.state(state)
        self.reply_btn.state(state)

    # ---------- translation ----------
    def send_translate(self, event=None):
        text = self.get_text(self.out_in)
        if not text:
            self.status.configure(text="Type your message first.")
            return "break"
        self._start("out", text, self.target_code(), self.lang_var.get())
        return "break"

    def reply_translate(self, event=None):
        text = self.get_text(self.reply_in)
        if not text:
            self.status.configure(text="Paste their reply first.")
            return "break"
        self._start("reply", text, self.my_code(), self.my_lang_var.get())
        return "break"

    def _start(self, kind, text, target, target_name):
        if self.busy:
            self.status.configure(text="Please wait - a translation is already running.")
            return
        self.busy = True
        self.set_busy(True)
        self.status.configure(text="Translating to %s..." % target_name)
        threading.Thread(target=self._worker, args=(kind, text, target, target_name),
                         daemon=True).start()

    def _worker(self, kind, text, target, target_name):
        try:
            translated, detected = translate(text, target)
            self.msg_queue.put(("ok", kind, text, translated, detected, target, target_name))
        except Exception as exc:  # noqa: BLE001 - show any network/parse error to the user
            self.msg_queue.put(("error", str(exc)))

    def _poll_queue(self):
        try:
            while True:
                msg = self.msg_queue.get_nowait()
                if msg[0] == "ok":
                    _, kind, source, translated, detected, target, target_name = msg
                    self._handle_ok(kind, source, translated, detected, target, target_name)
                else:
                    self._handle_error(msg[1])
        except queue.Empty:
            pass
        try:
            self.root.after(100, self._poll_queue)
        except tk.TclError:
            pass

    def _handle_ok(self, kind, source, translated, detected, target, target_name):
        self.busy = False
        self.set_busy(False)
        if kind == "out":
            self.set_output(self.out_out, translated)
        else:
            self.set_output(self.reply_out, translated)
        self.copy_to_clipboard(translated)

        extra = ""
        if detected and detected != target and detected != self.my_code():
            extra = " (detected %s)" % lang_name(detected)
        if kind == "out":
            msg = "Translated to %s%s. Copied to clipboard - paste it in Telegram." % (target_name, extra)
        else:
            msg = "Reply translated to %s%s. Copied to clipboard." % (target_name, extra)
        self.status.configure(text=msg)

        entry = {
            "ts": time.time(),
            "kind": kind,
            "source": source,
            "translated": translated,
            "detected": detected,
            "target": target,
            "target_name": target_name,
        }
        self.history.insert(0, entry)
        del self.history[HISTORY_LIMIT:]
        self.save_state()
        self.refresh_history()

    def _handle_error(self, message):
        self.busy = False
        self.set_busy(False)
        self.status.configure(text="Translation failed. Check internet and try again.")
        messagebox.showerror("Translation failed", message)

    def paste_reply(self):
        try:
            text = self.root.clipboard_get()
        except tk.TclError:
            text = ""
        if not text.strip():
            self.status.configure(text="Clipboard is empty.")
            return
        self.reply_in.delete("1.0", "end")
        self.reply_in.insert("1.0", text)
        self.reply_translate()

    def on_send_translate(self, event=None):
        return self.send_translate(event)

    def on_reply_translate(self, event=None):
        return self.reply_translate(event)

    # ---------- state / history ----------
    def save_state(self):
        self.state["languages"] = {"my": self.my_lang_var.get(), "their": self.lang_var.get()}
        self.state["history"] = self.history
        save_state(self.state)

    def open_history(self):
        if self.history_window is not None and self.history_window.winfo_exists():
            self.history_window.lift()
            self.history_window.focus_set()
            return

        win = tk.Toplevel(self.root)
        win.title("History - last %d translations" % HISTORY_LIMIT)
        win.geometry("680x520")
        win.minsize(560, 420)
        win.configure(bg="#15171c")
        self.history_window = win

        outer = ttk.Frame(win, padding=14)
        outer.pack(fill="both", expand=True)
        ttk.Label(outer, text="Recent translations", style="Title.TLabel").pack(anchor="w")
        ttk.Label(outer, text="Select an entry to see the full text. Double-click to copy the translation.",
                  style="Hint.TLabel").pack(anchor="w", pady=(2, 8))

        list_frame = ttk.Frame(outer)
        list_frame.pack(fill="both", expand=True)
        scroll = ttk.Scrollbar(list_frame, orient="vertical")
        self.history_list = tk.Listbox(list_frame, bg="#20232b", fg="#ffffff",
                                       selectbackground="#2f6fed", selectforeground="#ffffff",
                                       font=("Segoe UI", 10), relief="flat",
                                       highlightthickness=0, activestyle="none",
                                       yscrollcommand=scroll.set, exportselection=False)
        scroll.configure(command=self.history_list.yview)
        scroll.pack(side="right", fill="y")
        self.history_list.pack(side="left", fill="both", expand=True)
        self.history_list.bind("<<ListboxSelect>>", self.on_history_select)
        self.history_list.bind("<Double-Button-1>", lambda e: self.copy_history("translated"))

        ttk.Label(outer, text="Details", style="Hint.TLabel").pack(anchor="w", pady=(10, 2))
        self.history_detail = tk.Text(outer, height=7, wrap="word", font=("Segoe UI", 10),
                                      bg="#20232b", fg="#e8e8ee", relief="flat",
                                      padx=8, pady=6, state="disabled")
        self.history_detail.pack(fill="x")

        btns = ttk.Frame(outer)
        btns.pack(fill="x", pady=(10, 0))
        ttk.Button(btns, text="Copy translation", style="Accent.TButton",
                   command=lambda: self.copy_history("translated")).pack(side="left")
        ttk.Button(btns, text="Copy original",
                   command=lambda: self.copy_history("source")).pack(side="left", padx=(8, 0))
        ttk.Button(btns, text="Clear history", command=self.clear_history).pack(side="left", padx=(8, 0))
        ttk.Button(btns, text="Close", command=win.destroy).pack(side="right")

        self.refresh_history()

    @staticmethod
    def _flat(text, limit=42):
        one = " ".join(str(text).split())
        return one if len(one) <= limit else one[:limit - 1] + "\u2026"

    def refresh_history(self):
        win = self.history_window
        if win is None or not win.winfo_exists():
            return
        self.history_list.delete(0, "end")
        for entry in self.history:
            stamp = time.strftime("%H:%M", time.localtime(entry.get("ts", 0)))
            code = str(entry.get("target", "")).split("-")[0].upper()
            label = "[%s] %s  %s \u2192 %s" % (
                stamp, code, self._flat(entry.get("source", "")), self._flat(entry.get("translated", "")))
            self.history_list.insert("end", label)
        self.set_history_detail(None)

    def set_history_detail(self, entry):
        self.history_detail.configure(state="normal")
        self.history_detail.delete("1.0", "end")
        if entry is None:
            self.history_detail.insert("1.0", "No entry selected.")
        else:
            detected = entry.get("detected") or ""
            head = "Original"
            if detected:
                head += " (detected %s)" % lang_name(detected)
            self.history_detail.insert("1.0", head + ":\n" + entry.get("source", "") +
                                       "\n\nTranslation (%s):\n" % entry.get("target_name", "") +
                                       entry.get("translated", ""))
        self.history_detail.configure(state="disabled")

    def selected_history(self):
        sel = self.history_list.curselection()
        if not sel:
            return None
        idx = sel[0]
        return self.history[idx] if 0 <= idx < len(self.history) else None

    def on_history_select(self, event=None):
        self.set_history_detail(self.selected_history())

    def copy_history(self, which):
        entry = self.selected_history()
        if entry is None:
            self.status.configure(text="Select a history entry first.")
            return
        text = entry.get(which, "")
        if not text:
            return
        self.copy_to_clipboard(text)
        self.status.configure(text="Copied from history.")

    def clear_history(self):
        if not self.history:
            return
        if not messagebox.askyesno("Clear history", "Delete all saved translations?"):
            return
        self.history = []
        self.save_state()
        self.refresh_history()
        self.status.configure(text="History cleared.")


def main():
    root = tk.Tk()
    TranslatorApp(root)
    root.mainloop()


if __name__ == "__main__":
    main()
