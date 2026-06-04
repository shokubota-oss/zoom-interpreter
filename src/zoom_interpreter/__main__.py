import uvicorn

from .config import settings

if __name__ == "__main__":
    uvicorn.run(
        "zoom_interpreter.app:app",
        host="0.0.0.0",
        port=settings.port,
        reload=False,
    )
