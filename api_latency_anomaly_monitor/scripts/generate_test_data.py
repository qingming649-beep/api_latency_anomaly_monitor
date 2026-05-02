import sys
import os
from datetime import datetime, timedelta
import random
import json
import httpx

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

SERVICES = [
    "user-service",
    "order-service",
    "payment-service",
    "product-service",
    "notification-service"
]

ENDPOINTS = {
    "user-service": [
        ("/api/users", 200, 50),
        ("/api/users/{id}", 200, 30),
        ("/api/users/login", 200, 80),
        ("/api/users/register", 201, 100),
    ],
    "order-service": [
        ("/api/orders", 200, 60),
        ("/api/orders/{id}", 200, 40),
        ("/api/orders/create", 201, 120),
        ("/api/orders/cancel", 200, 90),
    ],
    "payment-service": [
        ("/api/payments/process", 200, 200),
        ("/api/payments/refund", 200, 180),
        ("/api/payments/status", 200, 30),
    ],
    "product-service": [
        ("/api/products", 200, 40),
        ("/api/products/{id}", 200, 25),
        ("/api/products/search", 200, 50),
        ("/api/products/categories", 200, 35),
    ],
    "notification-service": [
        ("/api/notifications/send", 200, 150),
        ("/api/notifications/{id}", 200, 20),
        ("/api/notifications/list", 200, 30),
    ]
}

STATUS_CODES = {
    "success": [200, 201, 204],
    "client_error": [400, 401, 403, 404, 429],
    "server_error": [500, 502, 503, 504]
}

def generate_normal_log(
    start_time: datetime,
    end_time: datetime,
    service_name: str
):
    endpoints = ENDPOINTS.get(service_name, [])
    if not endpoints:
        return None
    
    endpoint = random.choice(endpoints)
    path_template, base_status, base_latency = endpoint
    
    path = path_template.replace("{id}", str(random.randint(1, 1000)))
    
    latency = base_latency + random.normalvariate(0, base_latency * 0.3)
    latency = max(1, latency)
    
    if random.random() < 0.95:
        status_code = random.choice(STATUS_CODES["success"])
    elif random.random() < 0.98:
        status_code = random.choice(STATUS_CODES["client_error"])
    else:
        status_code = random.choice(STATUS_CODES["server_error"])
    
    timestamp = start_time + timedelta(
        seconds=random.uniform(0, (end_time - start_time).total_seconds())
    )
    
    return {
        "path": path,
        "status_code": status_code,
        "latency": round(latency, 2),
        "timestamp": timestamp.isoformat(),
        "service_name": service_name
    }

def generate_anomaly_log(
    start_time: datetime,
    end_time: datetime,
    service_name: str,
    anomaly_type: str = "latency"
):
    endpoints = ENDPOINTS.get(service_name, [])
    if not endpoints:
        return None
    
    endpoint = random.choice(endpoints)
    path_template, base_status, base_latency = endpoint
    
    path = path_template.replace("{id}", str(random.randint(1, 1000)))
    
    if anomaly_type == "latency":
        latency = base_latency * (3 + random.random() * 5)
        status_code = random.choice(STATUS_CODES["success"])
    elif anomaly_type == "error":
        latency = base_latency * (1 + random.random() * 0.5)
        if random.random() < 0.5:
            status_code = random.choice(STATUS_CODES["client_error"])
        else:
            status_code = random.choice(STATUS_CODES["server_error"])
    else:
        latency = base_latency * (4 + random.random() * 6)
        status_code = random.choice(STATUS_CODES["server_error"])
    
    timestamp = start_time + timedelta(
        seconds=random.uniform(0, (end_time - start_time).total_seconds())
    )
    
    return {
        "path": path,
        "status_code": status_code,
        "latency": round(latency, 2),
        "timestamp": timestamp.isoformat(),
        "service_name": service_name
    }

def generate_test_data(
    hours: int = 24,
    logs_per_hour: int = 1000,
    include_anomalies: bool = True
):
    end_time = datetime.utcnow()
    start_time = end_time - timedelta(hours=hours)
    
    all_logs = []
    
    for hour in range(hours):
        hour_start = start_time + timedelta(hours=hour)
        hour_end = hour_start + timedelta(hours=1)
        
        for service in SERVICES:
            service_logs = int(logs_per_hour / len(SERVICES))
            
            for _ in range(service_logs):
                log = generate_normal_log(hour_start, hour_end, service)
                if log:
                    all_logs.append(log)
        
        if include_anomalies and hour >= hours - 2:
            anomaly_service = random.choice(SERVICES)
            anomaly_count = int(service_logs * 0.3)
            anomaly_type = random.choice(["latency", "error", "both"])
            
            for _ in range(anomaly_count):
                log = generate_anomaly_log(hour_start, hour_end, anomaly_service, anomaly_type)
                if log:
                    all_logs.append(log)
    
    all_logs.sort(key=lambda x: x["timestamp"])
    
    return all_logs

def send_logs_to_api(logs: list, api_url: str = "http://localhost:8000"):
    batch_size = 100
    total_batches = (len(logs) + batch_size - 1) // batch_size
    
    with httpx.Client(timeout=30.0) as client:
        for i in range(0, len(logs), batch_size):
            batch = logs[i:i + batch_size]
            batch_num = i // batch_size + 1
            
            try:
                response = client.post(
                    f"{api_url}/api/logs/bulk",
                    json={"logs": batch}
                )
                response.raise_for_status()
                print(f"Batch {batch_num}/{total_batches}: Sent {len(batch)} logs")
            except Exception as e:
                print(f"Batch {batch_num}/{total_batches}: Error - {str(e)}")

def save_logs_to_file(logs: list, filename: str):
    with open(filename, 'w', encoding='utf-8') as f:
        json.dump(logs, f, ensure_ascii=False, indent=2)
    print(f"Saved {len(logs)} logs to {filename}")

if __name__ == "__main__":
    import argparse
    
    parser = argparse.ArgumentParser(description="生成 API 延迟异常监控测试数据")
    parser.add_argument("--hours", type=int, default=24, help="生成数据的时间范围（小时）")
    parser.add_argument("--logs-per-hour", type=int, default=1000, help="每小时生成的日志数量")
    parser.add_argument("--no-anomalies", action="store_true", help="不包含异常数据")
    parser.add_argument("--send-to-api", action="store_true", help="发送数据到 API 服务")
    parser.add_argument("--api-url", type=str, default="http://localhost:8000", help="API 服务地址")
    parser.add_argument("--save-to-file", type=str, default=None, help="保存数据到文件")
    
    args = parser.parse_args()
    
    print(f"生成 {args.hours} 小时的测试数据，每小时 {args.logs_per_hour} 条日志...")
    print(f"包含异常数据: {not args.no_anomalies}")
    
    logs = generate_test_data(
        hours=args.hours,
        logs_per_hour=args.logs_per_hour,
        include_anomalies=not args.no_anomalies
    )
    
    print(f"共生成 {len(logs)} 条日志")
    
    if args.save_to_file:
        save_logs_to_file(logs, args.save_to_file)
    
    if args.send_to_api:
        print(f"\n发送数据到 {args.api_url}...")
        send_logs_to_api(logs, args.api_url)
        print("数据发送完成")
