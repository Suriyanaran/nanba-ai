"""
main.py
-------
Nanba AI Backend — Student Wellbeing & Support API.

Adheres strictly to mental-health safety architecture:
- Non-medical companion boundaries
- Deterministic crisis detection and safe bypass
- Structured trusted contacts & complaint submission
- Staff/Counselor escalation queues
- Audit logging & privacy protection
"""

import os
from contextlib import asynccontextmanager
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from dotenv import load_dotenv

from database import Base, engine
import models
from routes import (
    auth_routes,
    chat_routes,
    safety_routes,
    contact_routes,
    complaint_routes,
    staff_routes,
    alert_routes,
    mood_routes,
)

load_dotenv()


@asynccontextmanager
async def lifespan(app: FastAPI):
    # Safe database initialization and incremental column migration
    from database import DB_ENGINE, init_mongo_indexes
    if DB_ENGINE == "mongo":
        try:
            init_mongo_indexes()
        except Exception as e:
            print(f"[MongoDB Atlas Warning] Index setup: {e}")
    else:
        Base.metadata.create_all(bind=engine)
        try:
            models.safe_upgrade_sqlite()
        except Exception as e:
            print(f"[DB Migration Warning] Column verification: {e}")
    yield


app = FastAPI(
    title="Nanba AI - Student Wellbeing Platform",
    description="Safety-first AI companion, crisis response, and counselor escalation system.",
    version="1.0.0",
    lifespan=lifespan,
)

# CORS configuration for frontend dev server
ALLOWED_ORIGINS = [
    "http://localhost:5173",
    "http://127.0.0.1:5173",
    "http://localhost:3000",
    "http://127.0.0.1:3000",
]

app.add_middleware(
    CORSMiddleware,
    allow_origins=ALLOWED_ORIGINS,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Mount modular routers
app.include_router(auth_routes.router)
app.include_router(chat_routes.router)
app.include_router(safety_routes.router)
app.include_router(contact_routes.router)
app.include_router(alert_routes.router)
app.include_router(complaint_routes.router)
app.include_router(staff_routes.router)
app.include_router(mood_routes.router)


@app.get("/")
def root():
    return {
        "app": "Nanba AI",
        "status": "operational",
        "description": "Student Wellbeing & Safety Support Platform",
        "version": "1.0.0",
    }


@app.get("/health")
def health():
    return {"status": "ok"}
