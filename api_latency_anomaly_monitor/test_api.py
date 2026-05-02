import httpx
from datetime import datetime, timedelta
import json

BASE_URL = "http://localhost:8001"

def test_health():
    print("Testing health endpoint...")
    try:
        with httpx.Client(timeout=10.0) as client:
            response = client.get(f"{BASE_URL}/health")
            print(f"Status: {response.status_code}")
            print(f"Response: {response.json()}")
            return response.status_code == 200
    except Exception as e:
        print(f"Error: {e}")
        return False

def test_root():
    print("\nTesting root endpoint...")
    try:
        with httpx.Client(timeout=10.0) as client:
            response = client.get(f"{BASE_URL}/")
            print(f"Status: {response.status_code}")
            print(f"Response: {response.json()}")
            return response.status_code == 200
    except Exception as e:
        print(f"Error: {e}")
        return False

def test_create_log():
    print("\nTesting create log endpoint...")
    log_data = {
        "path": "/api/users",
        "status_code": 200,
        "latency": 150.5,
        "timestamp": datetime.utcnow().isoformat(),
        "service_name": "user-service"
    }
    
    try:
        with httpx.Client(timeout=10.0) as client:
            response = client.post(
                f"{BASE_URL}/api/logs/",
                json=log_data
            )
            print(f"Status: {response.status_code}")
            print(f"Response: {response.json()}")
            return response.status_code in [200, 201]
    except Exception as e:
        print(f"Error: {e}")
        return False

def test_bulk_create_logs():
    print("\nTesting bulk create logs endpoint...")
    
    logs = []
    base_time = datetime.utcnow() - timedelta(hours=1)
    
    for i in range(20):
        timestamp = base_time + timedelta(minutes=i * 3)
        logs.append({
            "path": "/api/orders",
            "status_code": 200 if i < 18 else (404 if i == 18 else 500),
            "latency": 100.0 + i * 5,
            "timestamp": timestamp.isoformat(),
            "service_name": "order-service"
        })
    
    try:
        with httpx.Client(timeout=10.0) as client:
            response = client.post(
                f"{BASE_URL}/api/logs/bulk",
                json={"logs": logs}
            )
            print(f"Status: {response.status_code}")
            print(f"Response: {response.json()}")
            return response.status_code in [200, 201]
    except Exception as e:
        print(f"Error: {e}")
        return False

def test_statistics():
    print("\nTesting statistics endpoint...")
    try:
        with httpx.Client(timeout=10.0) as client:
            response = client.get(f"{BASE_URL}/api/statistics/")
            print(f"Status: {response.status_code}")
            data = response.json()
            print(f"Response count: {len(data)}")
            if data:
                print(f"First item: {json.dumps(data[0], indent=2, default=str)}")
            return response.status_code == 200
    except Exception as e:
        print(f"Error: {e}")
        return False

def test_error_rate():
    print("\nTesting error rate endpoint...")
    try:
        with httpx.Client(timeout=10.0) as client:
            response = client.get(
                f"{BASE_URL}/api/statistics/error-rate",
                params={"service_name": "order-service"}
            )
            print(f"Status: {response.status_code}")
            print(f"Response: {response.json()}")
            return response.status_code == 200
    except Exception as e:
        print(f"Error: {e}")
        return False

def test_latency_metrics():
    print("\nTesting latency metrics endpoint...")
    try:
        with httpx.Client(timeout=10.0) as client:
            response = client.get(
                f"{BASE_URL}/api/statistics/latency",
                params={
                    "service_name": "order-service",
                    "path": "/api/orders"
                }
            )
            print(f"Status: {response.status_code}")
            print(f"Response: {response.json()}")
            return response.status_code == 200
    except Exception as e:
        print(f"Error: {e}")
        return False

def test_anomalies():
    print("\nTesting anomalies endpoint...")
    try:
        with httpx.Client(timeout=10.0) as client:
            response = client.get(f"{BASE_URL}/api/anomalies/")
            print(f"Status: {response.status_code}")
            data = response.json()
            print(f"Response count: {len(data)}")
            return response.status_code == 200
    except Exception as e:
        print(f"Error: {e}")
        return False

def run_all_tests():
    print("=" * 60)
    print("Running API Tests")
    print("=" * 60)
    
    tests = [
        ("Health", test_health),
        ("Root", test_root),
        ("Create Log", test_create_log),
        ("Bulk Create Logs", test_bulk_create_logs),
        ("Statistics", test_statistics),
        ("Error Rate", test_error_rate),
        ("Latency Metrics", test_latency_metrics),
        ("Anomalies", test_anomalies),
    ]
    
    results = []
    for name, test_func in tests:
        success = test_func()
        results.append((name, success))
        print(f"{'✓' if success else '✗'} {name}")
    
    print("\n" + "=" * 60)
    print("Test Results Summary")
    print("=" * 60)
    for name, success in results:
        status = "PASSED" if success else "FAILED"
        print(f"{status}: {name}")
    
    passed = sum(1 for _, s in results if s)
    total = len(results)
    print(f"\nTotal: {passed}/{total} tests passed")

if __name__ == "__main__":
    run_all_tests()
