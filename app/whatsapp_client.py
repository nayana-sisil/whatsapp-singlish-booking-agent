import httpx

from app.config import settings

# WhatsApp rejects text bodies longer than this.
MAX_TEXT_LENGTH = 4096


class WhatsAppClient:
    def __init__(self) -> None:
        self._http = httpx.AsyncClient(
            base_url=f"https://graph.facebook.com/{settings.graph_api_version}/{settings.whatsapp_phone_number_id}",
            headers={"Authorization": f"Bearer {settings.whatsapp_access_token}"},
            timeout=15.0,
        )

    async def send_text(self, to: str, body: str) -> None:
        response = await self._http.post(
            "/messages",
            json={
                "messaging_product": "whatsapp",
                "recipient_type": "individual",
                "to": to,
                "type": "text",
                "text": {"preview_url": False, "body": body[:MAX_TEXT_LENGTH]},
            },
        )
        response.raise_for_status()

    async def mark_as_read(self, message_id: str) -> None:
        response = await self._http.post(
            "/messages",
            json={"messaging_product": "whatsapp", "status": "read", "message_id": message_id},
        )
        response.raise_for_status()

    async def aclose(self) -> None:
        await self._http.aclose()
