"""FastAPI app. Routes are served at the root (the Vite dev proxy strips the /api
prefix), so the frontend calls /api/ask -> backend /ask.
"""
from __future__ import annotations

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.routes import ask, config, evals, feedback, health, review, runs, studio, traces

app = FastAPI(title="Supply Analytics — Talk to Data")

# Permissive CORS for local dev + tunnel demos (no auth in v1).
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(health.router)
app.include_router(ask.router)
app.include_router(review.router)
app.include_router(feedback.router)
app.include_router(runs.router)
app.include_router(config.router)
app.include_router(evals.router)
app.include_router(studio.router)
app.include_router(traces.router)
