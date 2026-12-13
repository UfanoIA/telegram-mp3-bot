"""Adaptador OPCIONAL de WhatsApp (WhatsApp Cloud API de Meta, vía webhook).

Requiere: pip install -r requirements-whatsapp.txt
Variables: WHATSAPP_TOKEN, WHATSAPP_PHONE_NUMBER_ID, WHATSAPP_VERIFY_TOKEN, WHATSAPP_PORT
ALLOWED_SENDERS debe contener los números en formato internacional sin '+', p. ej. 34600111222.
Necesitas exponer el webhook con HTTPS (p. ej. cloudflared / ngrok) y registrarlo en Meta.
"""
from __future__ import annotations

import asyncio
import logging
import os

from ..worker import Worker, WorkerError
from .base import ChatAdapter

log = logging.getLogger(__name__)
GRAPH = "https://graph.facebook.com/v21.0"


class WhatsAppAdapter(ChatAdapter):
    def __init__(self, worker: Worker):
        from fastapi import FastAPI, Query, Request
        from fastapi.responses import PlainTextResponse

        self.worker = worker
        self.token = os.environ["WHATSAPP_TOKEN"]
        self.phone_id = os.environ["WHATSAPP_PHONE_NUMBER_ID"]
        verify = os.environ["WHATSAPP_VERIFY_TOKEN"]
        self.app = FastAPI()

        @self.app.get("/webhook")
        async def verify_hook(
            mode: str = Query(alias="hub.mode"),
            token: str = Query(alias="hub.verify_token"),
            challenge: str = Query(alias="hub.challenge"),
        ):
            if mode == "subscribe" and token == verify:
                return PlainTextResponse(challenge)
            return PlainTextResponse("forbidden", status_code=403)

        @self.app.post("/webhook")
        async def incoming(req: Request):
            body = await req.json()
            for entry in body.get("entry", []):
                for change in entry.get("changes", []):
                    for msg in change.get("value", {}).get("messages", []):
                        if msg.get("type") == "text":
                            asyncio.create_task(self._process(msg["from"], msg["text"]["body"]))
            return {"ok": True}

    async def _process(self, sender: str, text: str) -> None:
        if not self.worker.is_allowed(sender):
            log.warning("Número no autorizado %s", sender)
            return
        await self._send(sender, "⏳ Descargando y convirtiendo…")
        try:
            res = await self.worker.handle(sender, text)
            await self._send(sender, f"✅ Guardado en {res.path}")
        except WorkerError as exc:
            await self._send(sender, f"❌ {exc}")
        except Exception:
            log.exception("Error inesperado")
            await self._send(sender, "❌ Error inesperado")

    async def _send(self, to: str, text: str) -> None:
        import httpx

        async with httpx.AsyncClient(timeout=20) as c:
            await c.post(
                f"{GRAPH}/{self.phone_id}/messages",
                headers={"Authorization": f"Bearer {self.token}"},
                json={"messaging_product": "whatsapp", "to": to, "type": "text", "text": {"body": text}},
            )

    def run(self) -> None:
        import uvicorn

        uvicorn.run(self.app, host="0.0.0.0", port=int(os.getenv("WHATSAPP_PORT", "8080")))
