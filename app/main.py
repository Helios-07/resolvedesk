from fastapi import FastAPI

from app.core.error_handlers import register_exception_handlers
from app.core.logging import setup_logging
from app.core.middleware import request_context_middleware
from app.api import auth, users

setup_logging()

app = FastAPI(title="ResolveDesk")
register_exception_handlers(app)
app.middleware("http")(request_context_middleware)
app.include_router(auth.router)
app.include_router(users.router)


@app.get("/health")
async def health() -> dict[str, str]:
    return {"status": "ok"}
