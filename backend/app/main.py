from fastapi import FastAPI

from app.api.projects import router as projects_router
from app.api.tasks import router as tasks_router


app = FastAPI(
    title="DevTeam AI",
    version="0.1.0",
)


app.include_router(tasks_router)
app.include_router(projects_router)


@app.get("/health")
def health():
    return {"status": "ok"}
