from fastapi import FastAPI

from app.api.tasks import router as tasks_router


app = FastAPI(
    title="DevTeam AI",
    version="0.1.0",
)


app.include_router(tasks_router)


@app.get("/health")
def health():
    return {"status": "ok"}