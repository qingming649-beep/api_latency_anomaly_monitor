from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from contextlib import asynccontextmanager
import logging
from app.config import settings
from app.database import engine, Base
from app.routers import logs, statistics, anomalies

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

@asynccontextmanager
async def lifespan(app: FastAPI):
    logger.info("启动 API 延迟异常监控系统...")
    Base.metadata.create_all(bind=engine)
    logger.info("数据库初始化完成")
    yield
    logger.info("关闭 API 延迟异常监控系统...")

app = FastAPI(
    title=settings.APP_NAME,
    version=settings.APP_VERSION,
    description="API 延迟异常监控后端服务 - 支持日志接收、P50/P95/P99 延迟统计、错误率分析和异常检测",
    lifespan=lifespan
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

@app.exception_handler(Exception)
async def global_exception_handler(request: Request, exc: Exception):
    logger.error(f"未处理的异常: {str(exc)}", exc_info=True)
    return JSONResponse(
        status_code=500,
        content={"message": "服务器内部错误", "success": False}
    )

app.include_router(logs.router)
app.include_router(statistics.router)
app.include_router(anomalies.router)

@app.get("/")
def root():
    return {
        "name": settings.APP_NAME,
        "version": settings.APP_VERSION,
        "status": "running",
        "docs": "/docs",
        "endpoints": {
            "logs": "/api/logs",
            "statistics": "/api/statistics",
            "anomalies": "/api/anomalies"
        }
    }

@app.get("/health")
def health_check():
    return {"status": "healthy", "service": settings.APP_NAME}
