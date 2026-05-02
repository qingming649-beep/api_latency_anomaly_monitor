from fastapi import APIRouter, Depends, Query, HTTPException, status
from sqlalchemy.orm import Session
from sqlalchemy import and_
from typing import Optional, List
from datetime import datetime, timedelta
from app.database import get_db
from app.models import AnomalyRecord
from app.schemas import AnomalyResponse, MessageResponse
from app.services.anomaly_service import AnomalyService

router = APIRouter(
    prefix="/api/anomalies",
    tags=["anomalies"],
    responses={404: {"description": "Not found"}},
)

@router.get("/", response_model=List[AnomalyResponse])
def get_anomalies(
    service_name: Optional[str] = Query(None, description="服务名称过滤"),
    path: Optional[str] = Query(None, description="接口路径过滤"),
    is_resolved: Optional[bool] = Query(None, description="是否已解决"),
    anomaly_type: Optional[str] = Query(None, description="异常类型过滤"),
    start_time: Optional[datetime] = Query(None, description="开始时间"),
    end_time: Optional[datetime] = Query(None, description="结束时间"),
    db: Session = Depends(get_db)
):
    query = db.query(AnomalyRecord)
    
    if service_name:
        query = query.filter(AnomalyRecord.service_name == service_name)
    if path:
        query = query.filter(AnomalyRecord.path == path)
    if is_resolved is not None:
        query = query.filter(AnomalyRecord.is_resolved == is_resolved)
    if anomaly_type:
        query = query.filter(AnomalyRecord.anomaly_type == anomaly_type)
    if start_time:
        query = query.filter(AnomalyRecord.detected_at >= start_time)
    if end_time:
        query = query.filter(AnomalyRecord.detected_at < end_time)
    
    anomalies = query.order_by(AnomalyRecord.detected_at.desc()).all()
    return anomalies

@router.get("/active", response_model=List[AnomalyResponse])
def get_active_anomalies(
    service_name: Optional[str] = Query(None, description="服务名称过滤"),
    db: Session = Depends(get_db)
):
    query = db.query(AnomalyRecord).filter(AnomalyRecord.is_resolved == False)
    
    if service_name:
        query = query.filter(AnomalyRecord.service_name == service_name)
    
    anomalies = query.order_by(AnomalyRecord.detected_at.desc()).all()
    return anomalies

@router.get("/{anomaly_id}", response_model=AnomalyResponse)
def get_anomaly(anomaly_id: int, db: Session = Depends(get_db)):
    anomaly = db.query(AnomalyRecord).filter(AnomalyRecord.id == anomaly_id).first()
    if anomaly is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="异常记录不存在"
        )
    return anomaly

@router.put("/{anomaly_id}/resolve", response_model=MessageResponse)
def resolve_anomaly(
    anomaly_id: int,
    resolution_note: Optional[str] = Query(None, description="解决说明"),
    db: Session = Depends(get_db)
):
    anomaly = AnomalyService.resolve_anomaly(db, anomaly_id, resolution_note)
    
    if anomaly is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="异常记录不存在或已解决"
        )
    
    return MessageResponse(message="异常已标记为已解决", success=True)

@router.post("/detect", response_model=MessageResponse)
def run_anomaly_detection(
    start_time: Optional[datetime] = Query(None, description="检测开始时间"),
    end_time: Optional[datetime] = Query(None, description="检测结束时间"),
    db: Session = Depends(get_db)
):
    if end_time is None:
        end_time = datetime.utcnow()
    if start_time is None:
        start_time = end_time - timedelta(minutes=10)
    
    anomalies = AnomalyService.detect_anomalies_for_window(db, start_time, end_time)
    
    return MessageResponse(
        message=f"异常检测完成，发现 {len(anomalies)} 个新异常",
        success=True
    )
