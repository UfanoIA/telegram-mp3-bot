"""Asistente para crear/editar el archivo .env.

Uso:  .venv/bin/python scripts/configure.py
Pide el token de @BotFather, lo valida con Telegram, detecta tu chat_id
(le escribes al bot y lo lee) y guarda todo en .env con permisos 600.
Variables de entorno TELEGRAM_BOT_TOKEN / ALLOWED_SENDERS evitan las preguntas.
"""
from __future__ import annotations

import getpass
import json
import os
import re
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
ENV = ROOT / ".env"
EXAMPLE = ROOT / ".env.example"
sys.path.insert(0, str(ROOT))


def api(token: str, method: str, **params) -> dict:
    url = f"https://api.telegram.org/bot{token}/{method}"
    if params:
        url += "?" + "&".join(f"{k}={v}" for k, v in params.items())
    try:
        with urllib.request.urlopen(url, timeout=40) as r:
            return json.load(r)
    except urllib.error.HTTPError as e:
        try:
            return json.load(e)
        except Exception:
            return {"ok": False, "description": str(e)}
    except Exception as e:  # sin red, DNS...
        return {"ok": False, "description": str(e)}


def read_env() -> dict[str, str]:
    src = ENV if ENV.exists() else EXAMPLE
    vals = {}
    for line in src.read_text(encoding="utf-8").splitlines():
        m = re.match(r"^([A-Z_]+)=(.*)$", line)
        if m:
            vals[m.group(1)] = m.group(2)
    return vals


def write_env(updates: dict[str, str]) -> None:
    src = ENV if ENV.exists() else EXAMPLE
    lines = src.read_text(encoding="utf-8").splitlines()
    done = set()
    for i, line in enumerate(lines):
        m = re.match(r"^([A-Z_]+)=", line)
        if m and m.group(1) in updates:
            lines[i] = f"{m.group(1)}={updates[m.group(1)]}"
            done.add(m.group(1))
    lines += [f"{k}={v}" for k, v in updates.items() if k not in done]
    tmp = ENV.with_suffix(".tmp")
    fd = os.open(tmp, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    with os.fdopen(fd, "w", encoding="utf-8") as f:
        f.write("\n".join(lines) + "\n")
    os.replace(tmp, ENV)
    os.chmod(ENV, 0o600)


def ask(prompt: str, default: str = "") -> str:
    if not sys.stdin.isatty():
        return default
    ans = input(f"{prompt}{f' [{default}]' if default else ''}: ").strip()
    return ans or default


def main() -> int:
    vals = read_env()
    updates: dict[str, str] = {}
    interactive = sys.stdin.isatty()

    # 1. Token
    token = os.getenv("TELEGRAM_BOT_TOKEN", "").strip() or vals.get("TELEGRAM_BOT_TOKEN", "").strip()
    while True:
        if not token and interactive:
            print("\nPega el token que te dio @BotFather (no se mostrará al escribir).")
            token = getpass.getpass("TELEGRAM_BOT_TOKEN: ").strip()
        if not token:
            print("Sin token: edita .env más tarde y ejecuta de nuevo este asistente.")
            break
        me = api(token, "getMe")
        if me.get("ok"):
            print(f"Token válido: bot @{me['result']['username']}")
            break
        if "error_code" not in me:  # no hay conexión con Telegram: no podemos validar, se guarda igual
            print(f"Aviso: no se pudo contactar con Telegram para validar el token ({me.get('description')}).")
            break
        print(f"Telegram rechazó el token: {me.get('description')}")
        token = ""
        if not interactive:
            break
    if token:
        updates["TELEGRAM_BOT_TOKEN"] = token

    # 2. chat_id permitido
    senders = os.getenv("ALLOWED_SENDERS", "").strip() or vals.get("ALLOWED_SENDERS", "").strip()
    if not senders and token and interactive:
        print("\nAhora abre Telegram, busca tu bot y envíale /start.")
        input("Cuando lo hayas enviado, pulsa Enter aquí... ")
        found: dict[str, str] = {}
        for _ in range(3):
            upd = api(token, "getUpdates", timeout=10)
            for u in upd.get("result", []):
                chat = (u.get("message") or {}).get("chat") or {}
                if "id" in chat:
                    found[str(chat["id"])] = chat.get("username") or chat.get("first_name") or ""
            if found:
                break
            time.sleep(2)
        if found:
            for cid, name in found.items():
                print(f"  chat_id {cid}  ({name})")
            senders = ask("chat_id(s) autorizados, separados por coma", ",".join(found))
        else:
            print("No vi ningún mensaje. Puedes ponerlo luego: envía /id al bot cuando esté en marcha.")
            senders = ask("chat_id(s) autorizados (vacío para dejarlo para luego)")
    if senders:
        updates["ALLOWED_SENDERS"] = senders

    # 3. Carpeta de música
    if not vals.get("MUSIC_DIR", "").strip():
        from bot.config import default_music_dir

        updates["MUSIC_DIR"] = ask("Carpeta donde guardar los MP3", str(default_music_dir()))

    write_env(updates)
    print(f"\nConfiguración guardada en {ENV} (permisos 600).")
    return 0


if __name__ == "__main__":
    sys.exit(main())
