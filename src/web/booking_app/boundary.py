"""Small ASGI guard: cap bodies before JSON parsing and trust a configured origin."""

from urllib.parse import urlsplit

from starlette.responses import JSONResponse


class RequestBoundary:
    def __init__(self, app, settings):
        self.app = app
        self.settings = settings

    async def __call__(self, scope, receive, send):
        if scope['type'] != 'http':
            return await self.app(scope, receive, send)
        headers = {key.lower(): value for key, value in scope['headers']}
        origin = self.settings.public_origin
        if origin:
            host = headers.get(b'host', b'').decode('latin1').lower()
            if host != urlsplit(origin).netloc.lower():
                return await JSONResponse({'detail': 'Unrecognized request host.'}, 400)(scope, receive, send)
        # Buffer only a bounded body; do not trust Content-Length or transfer framing.
        body = bytearray()
        while True:
            message = await receive()
            if message['type'] == 'http.disconnect':
                return
            chunk = message.get('body', b'')
            if len(body) + len(chunk) > self.settings.max_request_bytes:
                return await JSONResponse({'detail': 'Request body is too large.'}, 413)(scope, receive, send)
            body.extend(chunk)
            if not message.get('more_body', False):
                break
        delivered = False

        async def bounded_receive():
            nonlocal delivered
            if not delivered:
                delivered = True
                return {'type': 'http.request', 'body': bytes(body), 'more_body': False}
            return await receive()

        await self.app(scope, bounded_receive, send)
