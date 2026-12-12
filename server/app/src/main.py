from fastapi import FastAPI

from src.routers import auth

app = FastAPI(title="Publication tracker")
app.include_router(auth.router)