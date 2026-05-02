from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session
from typing import Optional, List, Dict, Any
from datetime import datetime, timedelta
from app.database import get_db
from app.schemas import StatisticsResponse, ServiceOverview, LatencyMetrics, ErrorMetrics
from app.services.statistics_service import StatisticsService

router = APIRouter(
    prefix="/api/statistics",
    tags=["statistics"],
    responses={404: {"description": "Not found"}},
)

@router.get("/", response_model=List[Dict[str, Any]])
def get_statistics(
    service_name: Optional[str] = Query(None, description="服务名称过滤"),
    path: Optional[str] = Query(None, description="接口路径过滤"),
    start_time: Optional[datetime] = Query(None, description="开始时间"),
    end_time: Optional[datetime] = Query(None, description="结束时间"),
    window_minutes: int = Query(60, ge=1, le=1440, description="时间窗口分钟数"),
    db: Session = Depends(get_db)
):
    if end_time is None:
        end_time = datetime.utcnow()
    if start_time is None:
        start_time = end_time - timedelta(hours=1)
    
    stats = StatisticsService.aggregate_statistics(
        db, start_time, end_time, service_name, path
    )
    
    result = []
    for key, stat in stats.items():
        result.append({
            "service_name": stat["service_name"],
            "path": stat["path"],
            "window_start": stat["window_start"],
            "window_end": stat["window_end"],
            "total_requests": stat["total_requests"],
            "error_count": stat["error_count"],
            "error_rate": stat["error_rate"],
            "p50_latency": stat["latency_metrics"].p50,
            "p95_latency": stat["latency_metrics"].p95,
            "p99_latency": stat["latency_metrics"].p99,
            "avg_latency": stat["latency_metrics"].avg,
            "min_latency": stat["latency_metrics"].min,
            "max_latency": stat["latency_metrics"].max
        })
    
    return result

@router.get("/latency", response_model=Dict[str, Any])
def get_latency_metrics(
    service_name: str = Query(..., description="服务名称"),
    path: str = Query(..., description="接口路径"),
    start_time: Optional[datetime] = Query(None, description="开始时间"),
    end_time: Optional[datetime] = Query(None, description="结束时间"),
    db: Session = Depends(get_db)
):
    if end_time is None:
        end_time = datetime.utcnow()
    if start_time is None:
        start_time = end_time - timedelta(hours=1)
    
    stats = StatisticsService.aggregate_statistics(
        db, start_time, end_time, service_name, path
    )
    
    key = (service_name, path)
    if key not in stats:
        return {
            "message": "未找到数据",
            "metrics": None
        }
    
    stat = stats[key]
    return {
        "service_name": service_name,
        "path": path,
        "time_range": {
            "start": start_time,
            "end": end_time
        },
        "metrics": {
            "p50": stat["latency_metrics"].p50,
            "p95": stat["latency_metrics"].p95,
            "p99": stat["latency_metrics"].p99,
            "avg": stat["latency_metrics"].avg,
            "min": stat["latency_metrics"].min,
            "max": stat["latency_metrics"].max,
            "count": stat["latency_metrics"].count
        }
    }

@router.get("/error-rate", response_model=Dict[str, Any])
def get_error_rate(
    service_name: str = Query(..., description="服务名称"),
    path: Optional[str] = Query(None, description="接口路径（可选）"),
    start_time: Optional[datetime] = Query(None, description="开始时间"),
    end_time: Optional[datetime] = Query(None, description="结束时间"),
    db: Session = Depends(get_db)
):
    if end_time is None:
        end_time = datetime.utcnow()
    if start_time is None:
        start_time = end_time - timedelta(hours=1)
    
    stats = StatisticsService.aggregate_statistics(
        db, start_time, end_time, service_name, path
    )
    
    if not stats:
        return {
            "message": "未找到数据",
            "error_metrics": None
        }
    
    total_requests = sum(stat["total_requests"] for stat in stats.values())
    total_errors = sum(stat["error_count"] for stat in stats.values())
    error_rate = total_errors / total_requests if total_requests > 0 else 0.0
    
    all_error_codes = {}
    for stat in stats.values():
        for code, count in stat["error_status_codes"].items():
            all_error_codes[code] = all_error_codes.get(code, 0) + count
    
    return {
        "service_name": service_name,
        "path": path or "all",
        "time_range": {
            "start": start_time,
            "end": end_time
        },
        "error_metrics": {
            "total_requests": total_requests,
            "error_count": total_errors,
            "error_rate": error_rate,
            "error_status_codes": all_error_codes
        }
    }

@router.get("/overview/{service_name}", response_model=Dict[str, Any])
def get_service_overview(
    service_name: str,
    hours: int = Query(1, ge=1, le=168, description="统计时长（小时）"),
    db: Session = Depends(get_db)
):
    overview = StatisticsService.get_service_overview(db, service_name, hours)
    return overview
