from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api.approvals import router as approvals_router
from app.api.auth import router as auth_router
from app.api.cases import router as cases_router
from app.api.demo import router as demo_router
from app.api.users import router as users_router
from app.core.config import settings
from app.database.session import Base, engine
from app import models


@asynccontextmanager
async def lifespan(application: FastAPI):
    if settings.auto_create_tables:
        Base.metadata.create_all(bind=engine)
    yield


app = FastAPI(
    title=settings.app_name,
    version="0.3.0",
    description="Autonomous Business Exception Resolution",
    lifespan=lifespan,
)

origins = [item.strip() for item in settings.cors_origins.split(",") if item.strip()]
app.add_middleware(
    CORSMiddleware,
    allow_origins=origins,
    allow_credentials=True,
    allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"],
    allow_headers=["Authorization", "Content-Type"],
)

app.include_router(cases_router)
app.include_router(approvals_router)
app.include_router(auth_router)
app.include_router(users_router)
app.include_router(demo_router)


@app.get("/health", tags=["health"])
def health():
    return {"status": "ok", "service": settings.app_name, "version": app.version}
