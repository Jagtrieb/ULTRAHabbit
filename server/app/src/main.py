from fastapi import FastAPI

from src.routers import auth, users

app = FastAPI(title="Publication tracker")
app.include_router(auth.router)
app.include_router(users.router)