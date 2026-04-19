from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from api import auth, chat, player, session
from core.database import connect_db, disconnect_db


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Khởi tạo và đóng DB client theo vòng đời ứng dụng."""
    await connect_db()
    yield
    await disconnect_db()


app = FastAPI(
    title="Thấu Cảm API",
    description="Multi-Agent Empathy System Backend",
    version="1.0.0",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# ── Register API Routers ────────────────────────────────
app.include_router(auth.router,    prefix="/auth",    tags=["Auth"])
app.include_router(chat.router,    prefix="/chat",    tags=["Chat"])
app.include_router(player.router,  prefix="/player",  tags=["Player"])
app.include_router(session.router, prefix="/session", tags=["Session"])


@app.get("/health")
async def health_check():
    return {"status": "ok", "service": "thaucam-backend"}


if __name__ == "__main__":
    import uvicorn
    from core.config import settings

    uvicorn.run(
        "main:app",
        host=settings.APP_HOST,
        port=settings.APP_PORT,
        reload=settings.DEBUG,
    )
