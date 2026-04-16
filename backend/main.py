from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api.assistant import router as assistant_router
from app.api.map import router as map_router
from app.api.route import router as route_router
from app.api.saved import router as saved_router
from app.core.config import get_settings

settings = get_settings()

app = FastAPI(
    title="AI Navigation Backend",
    version="1.0.0",
    description="Traffic-aware routing and assistant planning API",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(map_router, prefix="/map", tags=["map"])
app.include_router(route_router, prefix="/route", tags=["route"])
app.include_router(assistant_router, prefix="/assistant", tags=["assistant"])
app.include_router(saved_router, prefix="/saved", tags=["saved"])


@app.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok"}
