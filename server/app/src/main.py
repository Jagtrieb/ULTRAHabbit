from fastapi import FastAPI

from src.routers import auth, checkins, habits, system

app = FastAPI(title="ULTRAHabbit API", version="0.1.0")
app.include_router(system.router)
app.include_router(auth.router)
app.include_router(habits.router)
app.include_router(checkins.router)
