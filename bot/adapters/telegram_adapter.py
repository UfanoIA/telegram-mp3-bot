"""Adaptador de Telegram (python-telegram-bot v21+)."""
from __future__ import annotations

import logging

from telegram import Update
from telegram.ext import Application, CommandHandler, ContextTypes, MessageHandler, filters

from ..worker import Worker, WorkerError
from .base import ChatAdapter

log = logging.getLogger(__name__)
TELEGRAM_UPLOAD_LIMIT = 50 * 1024 * 1024  # límite de la Bot API para enviar archivos


class TelegramAdapter(ChatAdapter):
    def __init__(self, worker: Worker):
        self.worker = worker
        if not worker.cfg.telegram_token:
            raise SystemExit("Falta TELEGRAM_BOT_TOKEN")
        self.app = Application.builder().token(worker.cfg.telegram_token).build()
        self.app.add_handler(CommandHandler(["start", "id"], self.cmd_start))
        self.app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, self.on_text))

    async def cmd_start(self, update: Update, ctx: ContextTypes.DEFAULT_TYPE) -> None:
        chat_id = update.effective_chat.id
        allowed = "sí" if self.worker.is_allowed(chat_id) else "no (añádelo a ALLOWED_SENDERS)"
        await update.message.reply_text(
            f"Tu chat_id es {chat_id}. Autorizado: {allowed}.\nEnvíame un enlace de YouTube y lo guardo como MP3."
        )

    async def on_text(self, update: Update, ctx: ContextTypes.DEFAULT_TYPE) -> None:
        chat_id = update.effective_chat.id
        if not self.worker.is_allowed(chat_id):
            log.warning("Chat no autorizado %s", chat_id)
            return  # silencio: no revelar el bot a extraños
        status = await update.message.reply_text("⏳ Descargando y convirtiendo…")
        try:
            res = await self.worker.handle(chat_id, update.message.text)
        except WorkerError as exc:
            await status.edit_text(f"❌ {exc}")
            return
        except Exception:
            log.exception("Error inesperado")
            await status.edit_text("❌ Error inesperado, revisa los logs.")
            return
        await status.edit_text(f"✅ Guardado en {res.path}")
        if self.worker.cfg.send_audio_back and res.path.stat().st_size <= TELEGRAM_UPLOAD_LIMIT:
            with res.path.open("rb") as f:
                await update.message.reply_audio(f, title=res.title)

    def run(self) -> None:
        log.info("Bot de Telegram iniciado (polling)")
        self.app.run_polling(allowed_updates=Update.ALL_TYPES)
