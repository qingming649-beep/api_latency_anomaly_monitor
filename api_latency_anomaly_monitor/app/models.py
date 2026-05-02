from sqlalchemy import Column, Integer, String, Float, DateTime, Boolean, Text
from sqlalchemy.sql import func
from app.database import Base

class APILog(Base):
    __tablename__ = "api_logs"

    id = Column(Integer, primary_key=True, index=True)
    path = Column(String(255), nullable=False, index=True)
    status_code = Column(Integer, nullable=False)
    latency = Column(Float, nullable=False)  # 耗时，单位毫秒
    timestamp = Column(DateTime, nullable=False, index=True)
    service_name = Column(String(100), nullable=False, index=True)
    
    created_at = Column(DateTime, server_default=func.now())

class APIStatistics(Base):
    __tablename__ = "api_statistics"

    id = Column(Integer, primary_key=True, index=True)
    path = Column(String(255), nullable=False, index=True)
    service_name = Column(String(100), nullable=False, index=True)
    
    # 时间窗口
    window_start = Column(DateTime, nullable=False, index=True)
    window_end = Column(DateTime, nullable=False, index=True)
    
    # 统计数据
    total_requests = Column(Integer, default=0)
    error_count = Column(Integer, default=0)
    error_rate = Column(Float, default=0.0)
    
    # 延迟统计
    p50_latency = Column(Float, default=0.0)
    p95_latency = Column(Float, default=0.0)
    p99_latency = Column(Float, default=0.0)
    avg_latency = Column(Float, default=0.0)
    min_latency = Column(Float, default=0.0)
    max_latency = Column(Float, default=0.0)
    
    created_at = Column(DateTime, server_default=func.now())

class AnomalyRecord(Base):
    __tablename__ = "anomaly_records"

    id = Column(Integer, primary_key=True, index=True)
    path = Column(String(255), nullable=False, index=True)
    service_name = Column(String(100), nullable=False, index=True)
    
    # 异常类型
    anomaly_type = Column(String(50), nullable=False)  # latency_spike, error_rate_spike, etc.
    
    # 异常详情
    current_value = Column(Float, nullable=False)
    historical_baseline = Column(Float, nullable=False)
    threshold = Column(Float, nullable=False)
    
    # 时间
    detected_at = Column(DateTime, nullable=False, index=True)
    window_start = Column(DateTime, nullable=False)
    window_end = Column(DateTime, nullable=False)
    
    # 状态
    is_resolved = Column(Boolean, default=False)
    resolved_at = Column(DateTime, nullable=True)
    
    # 额外信息
    description = Column(Text, nullable=True)
    extra_metadata = Column(Text, nullable=True)  # JSON 格式的元数据
    
    created_at = Column(DateTime, server_default=func.now())
