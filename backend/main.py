
import os

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from topics import router as topics_router
from database import init_db
from auth import router as auth_router
from documents import router as documents_router
from quiz import router as quiz_router


app = FastAPI(
    title="GapFinder AI",
    description="AI-powered diagnostic study assistant",
    version="1.0.0"
)


# CORS CONFIGURATION
frontend_urls = os.getenv("FRONTEND_URL", "")

allowed_origins = [
    "http://localhost:5173",
    "http://127.0.0.1:5173",
]

allowed_origins.extend(
    url.strip().rstrip("/")
    for url in frontend_urls.split(",")
    if url.strip()
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=list(set(allowed_origins)),
    allow_credentials=False,
    allow_methods=["*"],
    allow_headers=["*"]
)


# DATABASE INITIALIZATION AND DEMO ACCOUNT
@app.on_event("startup")
def startup():
    init_db()

    if os.getenv("SEED_DEMO_USER", "").lower() == "true":
        from seed_demo import seed_demo_user
        seed_demo_user()


# API ROUTERS
app.include_router(auth_router)
app.include_router(documents_router)
app.include_router(topics_router)
app.include_router(quiz_router)


# HEALTH CHECKS
@app.get("/")
def home():
    return {
        "message": "GapFinder AI API is running",
        "status": "healthy"
    }


@app.get("/health")
def health():
    return {
        "status": "ok"
    }
