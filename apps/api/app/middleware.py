from __future__ import annotations

from starlette.types import ASGIApp, Message, Receive, Scope, Send


class RequestSizeLimitMiddleware:
    def __init__(self, app: ASGIApp, max_bytes: int, max_geojson_bytes: int = 2_097_152) -> None:
        self.app = app
        self.max_bytes = max_bytes
        self.max_geojson_bytes = max_geojson_bytes

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        path = scope.get("path")
        method = scope.get("method")
        if scope["type"] != "http" or method != "POST" or path not in {
            "/api/v1/readings",
            "/api/v1/study-areas/import",
            "/api/v1/satellite/search",
            "/api/v1/environmental-datasets/import",
        } and not (
            path.startswith("/api/v1/field/")
            or path in {"/api/v1/sampling-plans", "/api/v1/assessments/runs", "/api/v1/assessments/methods"}
        ):
            await self.app(scope, receive, send)
            return
        limit = self.max_geojson_bytes if path in {"/api/v1/study-areas/import", "/api/v1/satellite/search", "/api/v1/sampling-plans", "/api/v1/assessments/runs"} else self.max_bytes
        if path == "/api/v1/environmental-datasets/import":
            from app.core.config import settings

            limit = settings.aquasentinel_max_upload_bytes

        headers = {key.lower(): value for key, value in scope.get("headers", [])}
        content_length = headers.get(b"content-length")
        if content_length:
            try:
                if int(content_length) > limit:
                    await self._reject(send)
                    return
            except ValueError:
                await self._reject(send)
                return

        received = 0

        async def limited_receive() -> Message:
            nonlocal received
            message = await receive()
            if message["type"] == "http.request":
                received += len(message.get("body", b""))
                if received > limit:
                    raise _RequestTooLarge
            return message

        try:
            await self.app(scope, limited_receive, send)
        except _RequestTooLarge:
            await self._reject(send)

    @staticmethod
    async def _reject(send: Send) -> None:
        body = b'{"detail":"Request body exceeds the configured limit"}'
        await send({"type": "http.response.start", "status": 413, "headers": [(b"content-type", b"application/json"), (b"content-length", str(len(body)).encode())]})
        await send({"type": "http.response.body", "body": body})


class _RequestTooLarge(Exception):
    pass
