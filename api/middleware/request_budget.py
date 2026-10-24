"""Own a work budget until the ASGI response is closed."""

from core.request_scope import request_scope


class RequestBudgetMiddleware:
    def __init__(self, app):
        self.app = app

    async def __call__(self, scope, receive, send):
        if scope["type"] != "http":
            return await self.app(scope, receive, send)
        return await self._request(scope, receive, send)

    @request_scope
    async def _request(self, scope, receive, send):
        return await self.app(scope, receive, send)
