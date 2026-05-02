from pydantic import BaseModel, Field
from typing import Optional, List, Dict, Any
from datetime import datetime

class APILogCreate(BaseModel):
    path: str = Field(..., description="接口路径，如 /api/users")
    status_code: int = Field(..., ge=100, le=599, description="HTTP 状态码")
    latency: float = Field(..., gt=0, description="耗时，单位毫秒")
    timestamp: datetime = Field(..., description="调用时间戳")
    service_name: str = Field(..., description="服务名称")
    
    class Config:
        from_attributes = True

class APILogResponse(BaseModel):
    id: int
    path: str
    status_code: int
    latency: float
    timestamp: datetime
    service_name: str
    created_at: datetime
    
    class Config:
        from_attributes = True

class StatisticsResponse(BaseModel):
    path: str
    service_name: str
    window_start: datetime
    window_end: datetime
    
    total_requests: int
    error_count: int
    error_rate: float
    
    p50_latency: float
    p95_latency: float
    p99_latency: float
    avg_latency: float
    min_latency: float
    max_latency: float
    
    class Config:
        from_attributes = True

class AnomalyResponse(BaseModel):
    id: int
    path: str
    service_name: str
    anomaly_type: str
    current_value: float
    historical_baseline: float
    threshold: float
    detected_at: datetime
    window_start: datetime
    window_end: datetime
    is_resolved: bool
    resolved_at: Optional[datetime]
    description: Optional[str]
    
    class Config:
        from_attributes = True

class BulkLogCreate(BaseModel):
    logs: List[APILogCreate]

class StatsQueryParams(BaseModel):
    service_name: Optional[str] = None
    path: Optional[str] = None
    start_time: Optional[datetime] = None
    end_time: Optional[datetime] = None
    window_minutes: int = Field(default=60, ge=1, le=1440)

class AnomalyQueryParams(BaseModel):
    service_name: Optional[str] = None
    path: Optional[str] = None
    is_resolved: Optional[bool] = None
    anomaly_type: Optional[str] = None
    start_time: Optional[datetime] = None
    end_time: Optional[datetime] = None

class LatencyMetrics(BaseModel):
    p50: float
    p95: float
    p99: float
    avg: float
    min: float
    max: float
    count: int

class ErrorMetrics(BaseModel):
    total_requests: int
    error_count: int
    error_rate: float
    error_status_codes: Dict[int, int]

class ServiceOverview(BaseModel):
    service_name: str
    total_endpoints: int
    total_requests_last_hour: int
    error_rate_last_hour: float
    avg_p99_latency_last_hour: float
    active_anomalies: int

class MessageResponse(BaseModel):
    message: str
    success: bool = True
