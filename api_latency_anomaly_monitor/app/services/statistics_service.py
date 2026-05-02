from typing import List, Dict, Tuple, Optional
from datetime import datetime, timedelta
from sqlalchemy.orm import Session
from sqlalchemy import func, and_
import statistics
from app.models import APILog, APIStatistics
from app.schemas import LatencyMetrics, ErrorMetrics

class StatisticsService:
    
    @staticmethod
    def calculate_percentile(data: List[float], percentile: float) -> float:
        if not data:
            return 0.0
        
        sorted_data = sorted(data)
        n = len(sorted_data)
        
        if n == 0:
            return 0.0
        if n == 1:
            return sorted_data[0]
        
        index = (n - 1) * percentile / 100.0
        lower = int(index)
        upper = lower + 1
        
        if upper >= n:
            return sorted_data[-1]
        
        weight = index - lower
        return sorted_data[lower] * (1 - weight) + sorted_data[upper] * weight
    
    @staticmethod
    def calculate_latency_metrics(latencies: List[float]) -> LatencyMetrics:
        if not latencies:
            return LatencyMetrics(
                p50=0.0,
                p95=0.0,
                p99=0.0,
                avg=0.0,
                min=0.0,
                max=0.0,
                count=0
            )
        
        return LatencyMetrics(
            p50=StatisticsService.calculate_percentile(latencies, 50),
            p95=StatisticsService.calculate_percentile(latencies, 95),
            p99=StatisticsService.calculate_percentile(latencies, 99),
            avg=statistics.mean(latencies) if latencies else 0.0,
            min=min(latencies) if latencies else 0.0,
            max=max(latencies) if latencies else 0.0,
            count=len(latencies)
        )
    
    @staticmethod
    def get_logs_by_time_window(
        db: Session,
        start_time: datetime,
        end_time: datetime,
        service_name: Optional[str] = None,
        path: Optional[str] = None
    ) -> List[APILog]:
        query = db.query(APILog).filter(
            and_(
                APILog.timestamp >= start_time,
                APILog.timestamp < end_time
            )
        )
        
        if service_name:
            query = query.filter(APILog.service_name == service_name)
        
        if path:
            query = query.filter(APILog.path == path)
        
        return query.all()
    
    @staticmethod
    def aggregate_statistics(
        db: Session,
        start_time: datetime,
        end_time: datetime,
        service_name: Optional[str] = None,
        path: Optional[str] = None
    ) -> Dict[Tuple[str, str], Dict]:
        logs = StatisticsService.get_logs_by_time_window(
            db, start_time, end_time, service_name, path
        )
        
        grouped: Dict[Tuple[str, str], List[APILog]] = {}
        for log in logs:
            key = (log.service_name, log.path)
            if key not in grouped:
                grouped[key] = []
            grouped[key].append(log)
        
        results = {}
        for (service, path_key), log_list in grouped.items():
            latencies = [log.latency for log in log_list]
            total_requests = len(log_list)
            error_count = sum(1 for log in log_list if log.status_code >= 400)
            error_rate = error_count / total_requests if total_requests > 0 else 0.0
            
            error_status_codes: Dict[int, int] = {}
            for log in log_list:
                if log.status_code >= 400:
                    error_status_codes[log.status_code] = error_status_codes.get(log.status_code, 0) + 1
            
            latency_metrics = StatisticsService.calculate_latency_metrics(latencies)
            
            results[(service, path_key)] = {
                "service_name": service,
                "path": path_key,
                "window_start": start_time,
                "window_end": end_time,
                "total_requests": total_requests,
                "error_count": error_count,
                "error_rate": error_rate,
                "error_status_codes": error_status_codes,
                "latency_metrics": latency_metrics
            }
        
        return results
    
    @staticmethod
    def get_service_overview(
        db: Session,
        service_name: str,
        hours: int = 1
    ) -> Dict:
        end_time = datetime.utcnow()
        start_time = end_time - timedelta(hours=hours)
        
        logs = db.query(APILog).filter(
            and_(
                APILog.service_name == service_name,
                APILog.timestamp >= start_time,
                APILog.timestamp < end_time
            )
        ).all()
        
        if not logs:
            return {
                "service_name": service_name,
                "total_endpoints": 0,
                "total_requests_last_hour": 0,
                "error_rate_last_hour": 0.0,
                "avg_p99_latency_last_hour": 0.0,
                "active_anomalies": 0
            }
        
        paths = set(log.path for log in logs)
        total_requests = len(logs)
        error_count = sum(1 for log in logs if log.status_code >= 400)
        error_rate = error_count / total_requests if total_requests > 0 else 0.0
        
        from app.services.anomaly_service import AnomalyService
        active_anomalies = AnomalyService.get_active_anomalies_for_service(db, service_name)
        
        path_stats = StatisticsService.aggregate_statistics(
            db, start_time, end_time, service_name=service_name
        )
        
        p99_values = [stats["latency_metrics"].p99 for stats in path_stats.values()]
        avg_p99 = statistics.mean(p99_values) if p99_values else 0.0
        
        return {
            "service_name": service_name,
            "total_endpoints": len(paths),
            "total_requests_last_hour": total_requests,
            "error_rate_last_hour": error_rate,
            "avg_p99_latency_last_hour": avg_p99,
            "active_anomalies": len(active_anomalies)
        }
