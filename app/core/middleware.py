import logging
import time
import uuid

from fastapi import Request, Response

from app.core.error_handlers import error_response
from app.core.logging import request_id_ctx

logger = logging.getLogger("app.request")


async def request_context_middleware(request: Request, call_next) -> Response:
    request_id = (request.headers.get("X-Request-ID") or uuid.uuid4().hex)[:64]
    token = request_id_ctx.set(request_id)
    start = time.perf_counter()
    try:
        try:
            response = await call_next(request)
        except Exception:
            # Anything not handled above lands here: log the full traceback,
            # but never send internal details to the client.
            logger.exception("Unhandled error on %s %s", request.method, request.url.path)
            response = error_response(500, "internal_error", "Internal server error")
        duration_ms = (time.perf_counter() - start) * 1000
        response.headers["X-Request-ID"] = request_id
        logger.info(
            "%s %s -> %s (%.1f ms)",
            request.method, request.url.path, response.status_code, duration_ms,
        )
        return response
    finally:
        request_id_ctx.reset(token)
