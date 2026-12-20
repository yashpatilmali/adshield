"""AdShield AI API. Run from the backend folder:  uvicorn app.main:app --reload"""
from contextlib import asynccontextmanager

from fastapi import FastAPI, HTTPException, Request
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, JSONResponse

from app.config import FRONTEND_DIST, get_settings
from app.database.db import init_db
from app.routes import audit, dashboard, links, samples, system


@asynccontextmanager
async def lifespan(_: FastAPI):
    init_db()
    yield


app = FastAPI(title="AdShield AI API", version="1.0.0", lifespan=lifespan,
              description="Explainable advertisement audits.")
app.add_middleware(CORSMiddleware, allow_origins=list(get_settings().cors_origins),
                   allow_methods=["GET", "POST", "DELETE"], allow_headers=["*"])


@app.exception_handler(RequestValidationError)
async def validation_error(_: Request, error: RequestValidationError):
    """One readable sentence instead of Pydantic's nested list."""
    first = error.errors()[0]
    field = ".".join(str(part) for part in first["loc"] if part != "body")
    message = first["msg"].removeprefix("Value error, ")
    return JSONResponse({"detail": f"{field}: {message}" if field else message}, status_code=422)


for router in (audit.router, links.router, samples.router, dashboard.router, system.router):
    app.include_router(router)


# After `npm run build`, this one server also serves the web app.
@app.get("/{path:path}", include_in_schema=False)
def web_app(path: str):
    if path == "api" or path.startswith("api/"):
        raise HTTPException(404, "Not found.")
    index = FRONTEND_DIST / "index.html"
    if not index.is_file():
        return JSONResponse({"message": "API is running. Build the frontend, or run `npm run dev` in /frontend.",
                             "docs": "/docs"})
    requested = (FRONTEND_DIST / path).resolve()
    if requested.is_file() and requested.is_relative_to(FRONTEND_DIST.resolve()):
        return FileResponse(requested)
    return FileResponse(index)
