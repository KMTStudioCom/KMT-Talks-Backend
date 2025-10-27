from fastapi import FastAPI, Response, status, Request
from fastapi.middleware.cors import CORSMiddleware
from . import endpoints
import uvicorn
import time

from app.utils.config import config
from app.utils.connection_test import (
    supabase_connection_test,
    cloudflare_r2_connection_test,
    redis_connection_test,
)
from app.utils.logger import logger

# app = FastAPI()

if config.ENVIRONMENT == "production":
    app = FastAPI(docs_url=None, redoc_url=None,
                  openapi_url=None, reload=False)
else:
    app = FastAPI()


# 新增請求處理時間記錄中間件
@app.middleware("http")
async def add_process_time_header(request: Request, call_next):
    request_logger = logger.getChild("request")
    start_time = time.time()

    # 獲取請求路徑和方法
    path = request.url.path
    method = request.method

    response = await call_next(request)

    process_time = (time.time() - start_time) * 1000  # Convert to milliseconds
    request_logger.info(
        f"{method} {path} - process time: {process_time:.2f}ms")

    # 在響應頭中添加處理時間（可選）
    # response.headers["X-Process-Time"] = f"{process_time:.2f}ms"

    return response


@app.get("/")
async def root():
    return "Hello World!"


origins = [
    "http://localhost:3000",
    "https://talks.kmt.studio",
    "https://codepen.io",
    "https://cdpn.io",
    "https://kmt-studio-talks.pages.dev",
    "http://localhost:3001",
    "https://talks-dev.kmt.studio",
    "https://talks-beta.kmt.studio",
]

app.add_middleware(
    CORSMiddleware,
    allow_origins=origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

supabase_connection_test()
redis_connection_test()
# cloudflare_r2_connection_test()


def poetry_start():
    """Launched with `poetry run start` at root level"""
    uvicorn.run("app.main:app", host="0.0.0.0", port=8080, reload=True)


app.include_router(endpoints.router)
