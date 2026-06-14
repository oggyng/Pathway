from contextlib import asynccontextmanager

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware

from app.models import HealthResponse, ProfileResponse
from app.routers import analytics as analytics_router
from app.routers import coach as coach_router
from app.routers import interview as interview_router
from app.routers import jobs as jobs_router
from app.routers import resume as resume_router
from app.routers import roadmap as roadmap_router
from app.store import get_profile, init_db


@asynccontextmanager
async def lifespan(app: FastAPI):
    init_db()
    yield


app = FastAPI(title="PathwayAI", version="0.1.0", lifespan=lifespan)

app.include_router(coach_router.router)
app.include_router(roadmap_router.router)
app.include_router(resume_router.router)
app.include_router(jobs_router.router)
app.include_router(analytics_router.router)
app.include_router(interview_router.router)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:5173"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.get("/health", response_model=HealthResponse)
def health():
    return HealthResponse(status="ok", version="0.1.0")


@app.get("/api/profile", response_model=ProfileResponse)
def api_profile():
    profile = get_profile(1)
    if not profile:
        raise HTTPException(status_code=404, detail="Profile not found")
    return ProfileResponse(profile=profile)
