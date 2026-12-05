"""FastAPI application entry point."""

from fastapi import FastAPI

app = FastAPI(title="LastMileNet API", version="0.1.0")


@app.get("/health", tags=["health"])
def health_check() -> dict[str, str]:
    """Report whether the API process is responding."""
    return {"status": "ok"}