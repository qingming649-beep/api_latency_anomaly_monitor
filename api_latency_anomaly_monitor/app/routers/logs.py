from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session
from typing import List
from app.database import get_db
from app.models import APILog
from app.schemas import APILogCreate, APILogResponse, BulkLogCreate, MessageResponse

router = APIRouter(
    prefix="/api/logs",
    tags=["logs"],
    responses={404: {"description": "Not found"}},
)

@router.post("/", response_model=MessageResponse, status_code=status.HTTP_201_CREATED)
def create_log(log: APILogCreate, db: Session = Depends(get_db)):
    db_log = APILog(
        path=log.path,
        status_code=log.status_code,
        latency=log.latency,
        timestamp=log.timestamp,
        service_name=log.service_name
    )
    db.add(db_log)
    db.commit()
    db.refresh(db_log)
    return MessageResponse(message="日志创建成功", success=True)

@router.post("/bulk", response_model=MessageResponse, status_code=status.HTTP_201_CREATED)
def create_logs_bulk(bulk_data: BulkLogCreate, db: Session = Depends(get_db)):
    if not bulk_data.logs:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="日志列表不能为空"
        )
    
    db_logs = []
    for log in bulk_data.logs:
        db_log = APILog(
            path=log.path,
            status_code=log.status_code,
            latency=log.latency,
            timestamp=log.timestamp,
            service_name=log.service_name
        )
        db_logs.append(db_log)
    
    db.bulk_save_objects(db_logs)
    db.commit()
    
    return MessageResponse(message=f"成功创建 {len(db_logs)} 条日志", success=True)

@router.get("/{log_id}", response_model=APILogResponse)
def get_log(log_id: int, db: Session = Depends(get_db)):
    log = db.query(APILog).filter(APILog.id == log_id).first()
    if log is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="日志不存在"
        )
    return log
