from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.config import settings
from app.database import Base, engine
from app.audit import setup_audit_listeners
from app.routers import (
    collection,
    warehouse,
    exhibition,
    loan,
    transport,
    restoration,
    report,
    auth,
)

Base.metadata.create_all(bind=engine)
setup_audit_listeners()

app = FastAPI(
    title=settings.PROJECT_NAME,
    description="博物馆藏品与借展流转管理系统 - 后端API",
    version="1.0.0",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(auth.router, prefix=settings.API_V1_STR)
app.include_router(collection.router, prefix=settings.API_V1_STR)
app.include_router(warehouse.router, prefix=settings.API_V1_STR)
app.include_router(exhibition.router, prefix=settings.API_V1_STR)
app.include_router(loan.router, prefix=settings.API_V1_STR)
app.include_router(transport.router, prefix=settings.API_V1_STR)
app.include_router(restoration.router, prefix=settings.API_V1_STR)
app.include_router(report.router, prefix=settings.API_V1_STR)


@app.get("/")
async def root():
    return {
        "name": settings.PROJECT_NAME,
        "version": "1.0.0",
        "status": "running",
        "docs": "/docs",
    }


@app.get("/health")
async def health_check():
    return {"status": "healthy"}
