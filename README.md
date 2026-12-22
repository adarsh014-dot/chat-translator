# Chat Translator

A small desktop app for two-way translation in Telegram (or any) chats.

Type your message in your language, get a translation to send, then paste the other person's reply to read it in your language.

## Features

- **Two-way translation**: your message to their language, their reply to your language.
- **37 languages** with auto-detected source language.
- **Language swap**: switch which language you write in and which you translate to.
- **Remembers your last language choice**.
- **Copy and Clear buttons** for every box.
- **Translation history**: keeps the last 20 translations in a History window with copy buttons.
- **Background translation**: the window stays responsive while a translation runs.
- **Auto-copy**: the translation is copied to the clipboard when ready.

## Requirements

- Windows with Python 3.10 or newer (Tkinter is included with the standard Python installer).
- An internet connection.

No third-party packages are needed.

## Run

```bash
python translator.pyw
```

On Windows you can also double-click `translator.pyw` (or make a shortcut with `pythonw.exe` so no console window opens).

## Tests

```bash
python -m unittest discover -s tests -v
```

GitHub Actions runs these tests on every push and pull request.

## How it works

- Uses the public Google Translate endpoint (`clients5.google.com/translate_a/t`).
- History and the last chosen languages are saved in `%APPDATA%\ChatTranslator\state.json`.
- Short replies and slang can still be imperfect because the translation is automated.

## Files

- `translator.pyw` - the whole app (Tkinter UI, translation, history).
