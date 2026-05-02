import httpx
from datetime import datetime, timedelta
import json

BASE_URL = "http://localhost:8001"

def generate_historical_data():
    print("Generating historical baseline data...")
    
    logs = []
    base_time = datetime.now() - timedelta(hours=25)
    
    for hour in range(24):
        hour_time = base_time + timedelta(hours=hour)
        for minute in range(60):
            timestamp = hour_time + timedelta(minutes=minute)
            logs.append({
                "path": "/api/test-endpoint",
                "status_code": 200,
                "latency": 100.0 + minute % 10,
                "timestamp": timestamp.isoformat(),
                "service_name": "test-service"
            })
    
    print(f"Generated {len(logs)} historical log entries")
    return logs

def generate_anomaly_data():
    print("Generating anomaly data...")
    
    logs = []
    base_time = datetime.now() - timedelta(hours=1)
    
    for minute in range(60):
        timestamp = base_time + timedelta(minutes=minute)
        is_anomaly = minute >= 30
        logs.append({
            "path": "/api/test-endpoint",
            "status_code": 500 if is_anomaly and minute % 3 == 0 else 200,
            "latency": 500.0 + minute * 10 if is_anomaly else 100.0 + minute % 10,
            "timestamp": timestamp.isoformat(),
            "service_name": "test-service"
        })
    
    print(f"Generated {len(logs)} log entries with anomalies")
    return logs

def send_logs(logs):
    print(f"Sending {len(logs)} logs to API...")
    
    batch_size = 100
    with httpx.Client(timeout=30.0) as client:
        for i in range(0, len(logs), batch_size):
            batch = logs[i:i + batch_size]
            response = client.post(
                f"{BASE_URL}/api/logs/bulk",
                json={"logs": batch}
            )
            if response.status_code not in [200, 201]:
                print(f"Error sending batch: {response.status_code}")
                return False
            print(f"Sent batch {i//batch_size + 1}/{(len(logs) + batch_size - 1)//batch_size}")
    
    return True

def run_anomaly_detection():
    print("Running anomaly detection...")
    
    with httpx.Client(timeout=30.0) as client:
        response = client.post(
            f"{BASE_URL}/api/anomalies/detect",
            params={
                "start_time": (datetime.now() - timedelta(hours=2)).isoformat(),
                "end_time": datetime.now().isoformat()
            }
        )
        print(f"Status: {response.status_code}")
        print(f"Response: {response.json()}")
        return response.status_code == 200

def check_anomalies():
    print("Checking anomalies...")
    
    with httpx.Client(timeout=30.0) as client:
        response = client.get(f"{BASE_URL}/api/anomalies/")
        print(f"Status: {response.status_code}")
        data = response.json()
        print(f"Found {len(data)} anomalies:")
        for anomaly in data:
            print(f"  - Type: {anomaly['anomaly_type']}")
            print(f"    Service: {anomaly['service_name']}")
            print(f"    Path: {anomaly['path']}")
            print(f"    Current Value: {anomaly['current_value']}")
            print(f"    Baseline: {anomaly['historical_baseline']}")
            print(f"    Threshold: {anomaly['threshold']}")
            print(f"    Description: {anomaly['description']}")
            print()
        return response.status_code == 200

def check_statistics():
    print("Checking statistics...")
    
    with httpx.Client(timeout=30.0) as client:
        response = client.get(
            f"{BASE_URL}/api/statistics/latency",
            params={
                "service_name": "test-service",
                "path": "/api/test-endpoint"
            }
        )
        print(f"Status: {response.status_code}")
        data = response.json()
        print(f"Latency Metrics: {json.dumps(data, indent=2, default=str)}")
        return response.status_code == 200

def main():
    print("=" * 60)
    print("Testing Anomaly Detection")
    print("=" * 60)
    
    historical_logs = generate_historical_data()
    anomaly_logs = generate_anomaly_data()
    
    all_logs = historical_logs + anomaly_logs
    
    if not send_logs(all_logs):
        print("Failed to send logs")
        return
    
    print("\n" + "=" * 60)
    print("Checking Statistics Before Detection")
    print("=" * 60)
    check_statistics()
    
    print("\n" + "=" * 60)
    print("Running Anomaly Detection")
    print("=" * 60)
    run_anomaly_detection()
    
    print("\n" + "=" * 60)
    print("Checking Detected Anomalies")
    print("=" * 60)
    check_anomalies()
    
    print("\n" + "=" * 60)
    print("Test Complete")
    print("=" * 60)

if __name__ == "__main__":
    main()
