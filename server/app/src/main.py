from fastapi import FastAPI

from src.routers import auth, users, boards, categories, tasks, tags, system

app = FastAPI(title="Publication tracker")
app.include_router(system.router)
app.include_router(auth.router)
app.include_router(users.router)
app.include_router(boards.router)
app.include_router(categories.router)
app.include_router(tasks.router)
app.include_router(tags.router)
