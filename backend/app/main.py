from fastapi import FastAPI

from app.logging_config import configure_logging

configure_logging()

app = FastAPI(title="ai-tutor")


@app.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok"}
