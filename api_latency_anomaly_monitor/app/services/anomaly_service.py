from typing import List, Dict, Optional, Tuple
from datetime import datetime, timedelta
from sqlalchemy.orm import Session
from sqlalchemy import and_
import statistics
import json
from app.models import APILog, AnomalyRecord
from app.config import settings
from app.services.statistics_service import StatisticsService

class AnomalyType:
    LATENCY_SPIKE = "latency_spike"
    ERROR_RATE_SPIKE = "error_rate_spike"
    LATENCY_INCREASE = "latency_increase"
    ERROR_RATE_INCREASE = "error_rate_increase"

class AnomalyService:
    
    @staticmethod
    def get_historical_baseline(
        db: Session,
        service_name: str,
        path: str,
        current_start: datetime,
        historical_hours: int = 24
    ) -> Dict:
        historical_end = current_start
        historical_start = historical_end - timedelta(hours=historical_hours)
        
        logs = db.query(APILog).filter(
            and_(
                APILog.service_name == service_name,
                APILog.path == path,
                APILog.timestamp >= historical_start,
                APILog.timestamp < historical_end
            )
        ).all()
        
        if len(logs) < settings.ANOMALY_MIN_SAMPLES:
            return None
        
        latencies = [log.latency for log in logs]
        total_requests = len(logs)
        error_count = sum(1 for log in logs if log.status_code >= 400)
        
        return {
            "p50_latency": StatisticsService.calculate_percentile(latencies, 50),
            "p95_latency": StatisticsService.calculate_percentile(latencies, 95),
            "p99_latency": StatisticsService.calculate_percentile(latencies, 99),
            "avg_latency": statistics.mean(latencies),
            "error_rate": error_count / total_requests if total_requests > 0 else 0.0,
            "sample_count": len(logs)
        }
    
    @staticmethod
    def check_latency_anomaly(
        current_p99: float,
        baseline_p99: float,
        threshold_multiplier: float = None
    ) -> Tuple[bool, float, str]:
        if threshold_multiplier is None:
            threshold_multiplier = settings.ANOMALY_THRESHOLD_P99_MULTIPLIER
        
        threshold = baseline_p99 * threshold_multiplier
        is_anomaly = current_p99 > threshold
        
        description = f"当前 P99 延迟 {current_p99:.2f}ms 超过阈值 {threshold:.2f}ms（基线 {baseline_p99:.2f}ms 的 {threshold_multiplier} 倍）"
        
        return is_anomaly, threshold, description
    
    @staticmethod
    def check_error_rate_anomaly(
        current_error_rate: float,
        baseline_error_rate: float,
        threshold_ratio: float = None
    ) -> Tuple[bool, float, str]:
        if threshold_ratio is None:
            threshold_ratio = settings.ANOMALY_THRESHOLD_P99_MULTIPLIER
        
        threshold = max(baseline_error_rate * threshold_ratio, settings.ERROR_RATE_THRESHOLD)
        is_anomaly = current_error_rate > threshold
        
        description = f"当前错误率 {current_error_rate*100:.2f}% 超过阈值 {threshold*100:.2f}%"
        
        return is_anomaly, threshold, description
    
    @staticmethod
    def detect_anomalies_for_window(
        db: Session,
        start_time: datetime,
        end_time: datetime
    ) -> List[AnomalyRecord]:
        stats = StatisticsService.aggregate_statistics(db, start_time, end_time)
        
        anomalies = []
        
        for (service_name, path), current_stats in stats.items():
            baseline = AnomalyService.get_historical_baseline(
                db, service_name, path, start_time
            )
            
            if baseline is None:
                continue
            
            current_latency_p99 = current_stats["latency_metrics"].p99
            current_error_rate = current_stats["error_rate"]
            
            latency_anomaly, latency_threshold, latency_desc = AnomalyService.check_latency_anomaly(
                current_latency_p99, baseline["p99_latency"]
            )
            
            if latency_anomaly:
                existing = AnomalyService.get_recent_unresolved_anomaly(
                    db, service_name, path, AnomalyType.LATENCY_SPIKE
                )
                
                if not existing:
                    anomaly = AnomalyRecord(
                        service_name=service_name,
                        path=path,
                        anomaly_type=AnomalyType.LATENCY_SPIKE,
                        current_value=current_latency_p99,
                        historical_baseline=baseline["p99_latency"],
                        threshold=latency_threshold,
                        detected_at=datetime.utcnow(),
                        window_start=start_time,
                        window_end=end_time,
                        is_resolved=False,
                        description=latency_desc,
                        extra_metadata=json.dumps({
                            "baseline_p50": baseline["p50_latency"],
                            "baseline_p95": baseline["p95_latency"],
                            "baseline_avg": baseline["avg_latency"],
                            "current_p50": current_stats["latency_metrics"].p50,
                            "current_p95": current_stats["latency_metrics"].p95,
                            "current_avg": current_stats["latency_metrics"].avg,
                            "sample_count": current_stats["total_requests"]
                        })
                    )
                    db.add(anomaly)
                    anomalies.append(anomaly)
            
            error_anomaly, error_threshold, error_desc = AnomalyService.check_error_rate_anomaly(
                current_error_rate, baseline["error_rate"]
            )
            
            if error_anomaly:
                existing = AnomalyService.get_recent_unresolved_anomaly(
                    db, service_name, path, AnomalyType.ERROR_RATE_SPIKE
                )
                
                if not existing:
                    anomaly = AnomalyRecord(
                        service_name=service_name,
                        path=path,
                        anomaly_type=AnomalyType.ERROR_RATE_SPIKE,
                        current_value=current_error_rate,
                        historical_baseline=baseline["error_rate"],
                        threshold=error_threshold,
                        detected_at=datetime.utcnow(),
                        window_start=start_time,
                        window_end=end_time,
                        is_resolved=False,
                        description=error_desc,
                        extra_metadata=json.dumps({
                            "current_error_count": current_stats["error_count"],
                            "current_total": current_stats["total_requests"],
                            "error_status_codes": current_stats["error_status_codes"]
                        })
                    )
                    db.add(anomaly)
                    anomalies.append(anomaly)
        
        db.commit()
        return anomalies
    
    @staticmethod
    def get_recent_unresolved_anomaly(
        db: Session,
        service_name: str,
        path: str,
        anomaly_type: str,
        within_minutes: int = 30
    ) -> Optional[AnomalyRecord]:
        cutoff_time = datetime.utcnow() - timedelta(minutes=within_minutes)
        
        return db.query(AnomalyRecord).filter(
            and_(
                AnomalyRecord.service_name == service_name,
                AnomalyRecord.path == path,
                AnomalyRecord.anomaly_type == anomaly_type,
                AnomalyRecord.is_resolved == False,
                AnomalyRecord.detected_at >= cutoff_time
            )
        ).first()
    
    @staticmethod
    def get_active_anomalies_for_service(
        db: Session,
        service_name: str
    ) -> List[AnomalyRecord]:
        return db.query(AnomalyRecord).filter(
            and_(
                AnomalyRecord.service_name == service_name,
                AnomalyRecord.is_resolved == False
            )
        ).all()
    
    @staticmethod
    def resolve_anomaly(
        db: Session,
        anomaly_id: int,
        resolution_note: str = None
    ) -> Optional[AnomalyRecord]:
        anomaly = db.query(AnomalyRecord).filter(AnomalyRecord.id == anomaly_id).first()
        
        if anomaly and not anomaly.is_resolved:
            anomaly.is_resolved = True
            anomaly.resolved_at = datetime.utcnow()
            if resolution_note:
                if anomaly.description:
                    anomaly.description += f" | 解决说明: {resolution_note}"
                else:
                    anomaly.description = f"解决说明: {resolution_note}"
            db.commit()
            db.refresh(anomaly)
        
        return anomaly
