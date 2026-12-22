from fastapi import FastAPI

from app.core.error_handlers import register_exception_handlers
from app.core.logging import setup_logging
from app.core.middleware import request_context_middleware

setup_logging()

app = FastAPI(title="ResolveDesk")
register_exception_handlers(app)
app.middleware("http")(request_context_middleware)


@app.get("/health")
async def health() -> dict[str, str]:
    return {"status": "ok"}
