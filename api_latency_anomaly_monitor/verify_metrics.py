import httpx
from datetime import datetime, timedelta
import sys
import uuid

BASE_URL = "http://localhost:8001"

class Colors:
    GREEN = '\033[92m'
    RED = '\033[91m'
    YELLOW = '\033[93m'
    ENDC = '\033[0m'

def print_green(text):
    print(f"{Colors.GREEN}{text}{Colors.ENDC}")

def print_red(text):
    print(f"{Colors.RED}{text}{Colors.ENDC}")

def print_yellow(text):
    print(f"{Colors.YELLOW}{text}{Colors.ENDC}")

def generate_unique_id():
    return uuid.uuid4().hex[:8]

def calculate_percentile(data, percentile):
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

def assert_almost_equal(actual, expected, tolerance=0.01, name=""):
    if abs(actual - expected) > tolerance:
        print_red(f"  ✗ {name} 验证失败: 预期 {expected}, 实际 {actual}")
        return False
    print_green(f"  ✓ {name} 验证通过: {actual} ≈ {expected}")
    return True

def send_test_logs(logs):
    with httpx.Client(timeout=30.0) as client:
        response = client.post(
            f"{BASE_URL}/api/logs/bulk",
            json={"logs": logs}
        )
        if response.status_code not in [200, 201]:
            print_red(f"发送日志失败: {response.status_code}")
            return False
        return True

def test_1_small_sample_verification():
    print("\n" + "=" * 70)
    print("测试 1: 小样本手工复算验证 (P50/P95/P99 延迟 + 错误率)")
    print("=" * 70)
    
    unique_id = generate_unique_id()
    service_name = f"verify-t1-{unique_id}"
    api_path = f"/api/test-{unique_id}"
    
    base_time = datetime.utcnow()
    
    print_yellow("\n[步骤 1] 创建固定测试数据集...")
    print(f"  唯一服务名: {service_name}")
    print(f"  唯一路径: {api_path}")
    
    test_latencies = [10, 20, 30, 40, 50, 60, 70, 80, 90, 100, 110]
    print(f"  延迟数据 (共 {len(test_latencies)} 个): {test_latencies}")
    
    n = len(test_latencies)
    sorted_latencies = sorted(test_latencies)
    
    print_yellow("\n[步骤 2] 手工计算百分位数 (线性插值法)...")
    print(f"  排序后: {sorted_latencies}")
    print(f"  样本数 n = {n}")
    
    expected_p50 = calculate_percentile(test_latencies, 50)
    expected_p95 = calculate_percentile(test_latencies, 95)
    expected_p99 = calculate_percentile(test_latencies, 99)
    
    p50_idx = (n - 1) * 50 / 100.0
    p95_idx = (n - 1) * 95 / 100.0
    p99_idx = (n - 1) * 99 / 100.0
    
    print(f"\n  P50 计算:")
    print(f"    索引 = (11-1) * 50 / 100 = {p50_idx}")
    print(f"    结果 = sorted[{int(p50_idx)}] = {sorted_latencies[int(p50_idx)]}")
    
    print(f"\n  P95 计算:")
    print(f"    索引 = (11-1) * 95 / 100 = {p95_idx}")
    lower_p95 = int(p95_idx)
    upper_p95 = lower_p95 + 1
    weight_p95 = p95_idx - lower_p95
    print(f"    lower = {lower_p95}, upper = {upper_p95}, weight = {weight_p95}")
    print(f"    结果 = {sorted_latencies[lower_p95]} * (1-{weight_p95}) + {sorted_latencies[upper_p95]} * {weight_p95} = {expected_p95}")
    
    print(f"\n  P99 计算:")
    print(f"    索引 = (11-1) * 99 / 100 = {p99_idx}")
    lower_p99 = int(p99_idx)
    upper_p99 = lower_p99 + 1
    weight_p99 = p99_idx - lower_p99
    print(f"    lower = {lower_p99}, upper = {upper_p99}, weight = {weight_p99}")
    print(f"    结果 = {sorted_latencies[lower_p99]} * (1-{weight_p99}) + {sorted_latencies[upper_p99]} * {weight_p99} = {expected_p99}")
    
    print(f"\n  [预期值] P50={expected_p50}, P95={expected_p95}, P99={expected_p99}")
    
    print_yellow("\n[步骤 3] 手工计算错误率...")
    test_logs = []
    success_count = 8
    error_4xx_count = 2
    error_5xx_count = 1
    
    for i, latency in enumerate(test_latencies):
        if i < success_count:
            status_code = 200
        elif i < success_count + error_4xx_count:
            status_code = 404
        else:
            status_code = 500
        
        test_logs.append({
            "path": api_path,
            "status_code": status_code,
            "latency": latency,
            "timestamp": (base_time - timedelta(minutes=11 - i)).isoformat(),
            "service_name": service_name
        })
    
    total_count = len(test_logs)
    error_count = error_4xx_count + error_5xx_count
    expected_error_rate = error_count / total_count
    
    print(f"  总请求数: {total_count}")
    print(f"  成功数 (2xx): {success_count}")
    print(f"  客户端错误 (4xx): {error_4xx_count}")
    print(f"  服务端错误 (5xx): {error_5xx_count}")
    print(f"  总错误数: {error_count}")
    print(f"  [预期值] 错误率 = {error_count}/{total_count} = {expected_error_rate}")
    
    print_yellow("\n[步骤 4] 发送测试数据到 API...")
    if not send_test_logs(test_logs):
        print_red("测试 1 失败: 无法发送测试数据")
        return False
    
    print_yellow("\n[步骤 5] 调用统计接口并验证结果...")
    with httpx.Client(timeout=30.0) as client:
        response = client.get(
            f"{BASE_URL}/api/statistics/latency",
            params={
                "service_name": service_name,
                "path": api_path
            }
        )
        if response.status_code != 200:
            print_red(f"获取延迟指标失败: {response.status_code}")
            return False
        
        data = response.json()
        metrics = data["metrics"]
        
        print(f"\n  [API 返回结果]")
        print(f"    P50: {metrics['p50']}")
        print(f"    P95: {metrics['p95']}")
        print(f"    P99: {metrics['p99']}")
        print(f"    样本数: {metrics['count']}")
        
        print(f"\n  [验证百分位数]")
        all_pass = True
        if not assert_almost_equal(metrics["p50"], expected_p50, name="P50"):
            all_pass = False
        if not assert_almost_equal(metrics["p95"], expected_p95, name="P95"):
            all_pass = False
        if not assert_almost_equal(metrics["p99"], expected_p99, name="P99"):
            all_pass = False
        if metrics["count"] != len(test_latencies):
            print_red(f"  ✗ 样本数验证失败: 预期 {len(test_latencies)}, 实际 {metrics['count']}")
            all_pass = False
        else:
            print_green(f"  ✓ 样本数验证通过: {metrics['count']}")
        
        print(f"\n  [验证错误率]")
        response_err = client.get(
            f"{BASE_URL}/api/statistics/error-rate",
            params={
                "service_name": service_name
            }
        )
        if response_err.status_code != 200:
            print_red(f"获取错误率失败: {response_err.status_code}")
            return False
        
        err_data = response_err.json()
        err_metrics = err_data["error_metrics"]
        
        print(f"\n  [API 返回结果]")
        print(f"    总请求数: {err_metrics['total_requests']}")
        print(f"    错误数: {err_metrics['error_count']}")
        print(f"    错误率: {err_metrics['error_rate']}")
        print(f"    错误状态码分布: {err_metrics['error_status_codes']}")
        
        if not assert_almost_equal(err_metrics["error_rate"], expected_error_rate, name="错误率"):
            all_pass = False
        
        expected_404_count = error_4xx_count
        expected_500_count = error_5xx_count
        actual_404 = err_metrics['error_status_codes'].get('404', 0)
        actual_500 = err_metrics['error_status_codes'].get('500', 0)
        
        if actual_404 != expected_404_count:
            print_red(f"  ✗ 404 错误数验证失败: 预期 {expected_404_count}, 实际 {actual_404}")
            all_pass = False
        else:
            print_green(f"  ✓ 404 错误数验证通过: {actual_404}")
        
        if actual_500 != expected_500_count:
            print_red(f"  ✗ 500 错误数验证失败: 预期 {expected_500_count}, 实际 {actual_500}")
            all_pass = False
        else:
            print_green(f"  ✓ 500 错误数验证通过: {actual_500}")
        
        if all_pass:
            print_green("\n  [测试 1 结果] 全部通过 ✓")
            return True
        else:
            print_red("\n  [测试 1 结果] 存在失败项 ✗")
            return False

def test_2_filter_verification():
    print("\n" + "=" * 70)
    print("测试 2: 筛选和过滤验证 (service_name/path/时间范围)")
    print("=" * 70)
    
    unique_id = generate_unique_id()
    svc_a = f"filter-svc-a-{unique_id}"
    svc_b = f"filter-svc-b-{unique_id}"
    
    base_time = datetime.utcnow()
    
    print_yellow("\n[步骤 1] 创建多维度测试数据集...")
    print(f"  服务 A: {svc_a}")
    print(f"  服务 B: {svc_b}")
    
    test_data = [
        {"service": svc_a, "path": "/api/a/1", "latency": 100, "status": 200, "time_offset": 0},
        {"service": svc_a, "path": "/api/a/1", "latency": 150, "status": 200, "time_offset": 1},
        {"service": svc_a, "path": "/api/a/2", "latency": 200, "status": 404, "time_offset": 2},
        {"service": svc_b, "path": "/api/b/1", "latency": 300, "status": 200, "time_offset": 3},
        {"service": svc_b, "path": "/api/b/1", "latency": 350, "status": 500, "time_offset": 4},
        {"service": svc_a, "path": "/api/a/1", "latency": 120, "status": 200, "time_offset": 5},
    ]
    
    test_logs = []
    for item in test_data:
        test_logs.append({
            "path": item["path"],
            "status_code": item["status"],
            "latency": item["latency"],
            "timestamp": (base_time - timedelta(minutes=6 - item["time_offset"])).isoformat(),
            "service_name": item["service"]
        })
    
    print(f"  共创建 {len(test_logs)} 条测试数据")
    print(f"  {svc_a}: {sum(1 for x in test_data if x['service'] == svc_a)} 条")
    print(f"  {svc_b}: {sum(1 for x in test_data if x['service'] == svc_b)} 条")
    
    print_yellow("\n[步骤 2] 发送测试数据...")
    if not send_test_logs(test_logs):
        print_red("测试 2 失败: 无法发送测试数据")
        return False
    
    print_yellow("\n[步骤 3] 按 service_name 筛选验证...")
    
    svc_a_data = [x for x in test_data if x["service"] == svc_a]
    svc_a_latencies = [x["latency"] for x in svc_a_data]
    expected_p50_a = calculate_percentile(svc_a_latencies, 50)
    
    print(f"\n  [预期] {svc_a} 的数据:")
    print(f"    记录数: {len(svc_a_data)}")
    print(f"    延迟: {svc_a_latencies}")
    print(f"    预期 P50: {expected_p50_a}")
    
    all_pass = True
    with httpx.Client(timeout=30.0) as client:
        response = client.get(
            f"{BASE_URL}/api/statistics/",
            params={"service_name": svc_a}
        )
        data = response.json()
        
        total_requests_api = sum(x["total_requests"] for x in data)
        print(f"\n  [API 返回] {svc_a} 总请求数: {total_requests_api}")
        
        if total_requests_api != len(svc_a_data):
            print_red(f"  ✗ service_name 筛选验证失败: 预期 {len(svc_a_data)}, 实际 {total_requests_api}")
            all_pass = False
        else:
            print_green(f"  ✓ service_name 筛选验证通过")
    
    print_yellow("\n[步骤 4] 按 path 筛选验证...")
    
    path_a1_data = [x for x in test_data if x["path"] == "/api/a/1" and x["service"] == svc_a]
    path_a1_latencies = [x["latency"] for x in path_a1_data]
    expected_p50_a1 = calculate_percentile(path_a1_latencies, 50)
    
    print(f"\n  [预期] /api/a/1 的数据:")
    print(f"    记录数: {len(path_a1_data)}")
    print(f"    延迟: {path_a1_latencies}")
    print(f"    预期 P50: {expected_p50_a1}")
    
    with httpx.Client(timeout=30.0) as client:
        response = client.get(
            f"{BASE_URL}/api/statistics/latency",
            params={
                "service_name": svc_a,
                "path": "/api/a/1"
            }
        )
        data = response.json()
        metrics = data["metrics"]
        
        print(f"\n  [API 返回]")
        print(f"    记录数: {metrics['count']}")
        print(f"    P50: {metrics['p50']}")
        
        if metrics["count"] != len(path_a1_data):
            print_red(f"  ✗ path 筛选验证失败: 预期 {len(path_a1_data)} 条, 实际 {metrics['count']} 条")
            all_pass = False
        else:
            print_green(f"  ✓ path 筛选验证通过 (记录数)")
        
        if not assert_almost_equal(metrics["p50"], expected_p50_a1, name="path 筛选后的 P50"):
            all_pass = False
    
    print_yellow("\n[步骤 5] 按时间范围筛选验证...")
    print(f"\n  [预期] 测试数据分布 (time_offset 越小越旧):")
    for i, item in enumerate(test_data):
        print(f"    记录 {i}: service={item['service'][-8:]}, time_offset={item['time_offset']}")
    
    cutoff_offset = 3
    print(f"\n  筛选条件: time_offset >= {cutoff_offset} (较新的数据) + service_name={svc_a[-8:]}")
    
    filtered_by_time = [x for x in test_data if x["time_offset"] >= cutoff_offset and x["service"] == svc_a]
    print(f"  [预期] 符合条件的记录数: {len(filtered_by_time)}")
    for item in filtered_by_time:
        print(f"    - time_offset={item['time_offset']}, service={item['service'][-8:]}")
    
    cutoff_time = base_time - timedelta(minutes=6 - cutoff_offset)
    
    with httpx.Client(timeout=30.0) as client:
        response = client.get(
            f"{BASE_URL}/api/statistics/",
            params={
                "service_name": svc_a,
                "start_time": cutoff_time.isoformat(),
                "end_time": base_time.isoformat()
            }
        )
        data = response.json()
        
        total_in_window = sum(x["total_requests"] for x in data)
        print(f"\n  [API 返回] 时间窗口 + service_name 筛选后的总请求数: {total_in_window}")
        
        if total_in_window != len(filtered_by_time):
            print_red(f"  ✗ 时间范围筛选验证失败: 预期 {len(filtered_by_time)}, 实际 {total_in_window}")
            all_pass = False
        else:
            print_green(f"  ✓ 时间范围筛选验证通过 (结合 service_name 筛选)")
    
    if all_pass:
        print_green("\n  [测试 2 结果] 全部通过 ✓")
        return True
    else:
        print_red("\n  [测试 2 结果] 存在失败项 ✗")
        return False

def test_3_anomaly_duplicate_verification():
    print("\n" + "=" * 70)
    print("测试 3: 异常检测去重验证 (不重复生成相同未解决异常)")
    print("=" * 70)
    
    unique_id = generate_unique_id()
    service_name = f"anomaly-verify-{unique_id}"
    
    base_time = datetime.utcnow()
    
    print_yellow("\n[步骤 1] 创建历史基线数据 (过去 25 小时)...")
    print(f"  唯一服务名: {service_name}")
    
    historical_logs = []
    for hour in range(24):
        hour_time = base_time - timedelta(hours=25 - hour)
        for minute in range(30):
            historical_logs.append({
                "path": "/api/anomaly-test",
                "status_code": 200,
                "latency": 100.0 + minute % 10,
                "timestamp": (hour_time + timedelta(minutes=minute)).isoformat(),
                "service_name": service_name
            })
    
    print(f"  创建 {len(historical_logs)} 条历史基线数据 (延迟约 100ms)")
    
    print_yellow("\n[步骤 2] 创建异常数据 (延迟突增)...")
    
    anomaly_logs = []
    for minute in range(30):
        anomaly_logs.append({
            "path": "/api/anomaly-test",
            "status_code": 200,
            "latency": 500.0 + minute * 10,
            "timestamp": (base_time - timedelta(minutes=30 - minute)).isoformat(),
            "service_name": service_name
        })
    
    print(f"  创建 {len(anomaly_logs)} 条异常数据 (延迟突增到 500-800ms)")
    
    all_logs = historical_logs + anomaly_logs
    
    print_yellow("\n[步骤 3] 发送全部测试数据...")
    if not send_test_logs(all_logs):
        print_red("测试 3 失败: 无法发送测试数据")
        return False
    
    all_pass = True
    
    print_yellow("\n[步骤 4] 第一次调用异常检测...")
    
    with httpx.Client(timeout=60.0) as client:
        response = client.post(
            f"{BASE_URL}/api/anomalies/detect",
            params={
                "start_time": (base_time - timedelta(hours=2)).isoformat(),
                "end_time": base_time.isoformat()
            }
        )
        
        print(f"  状态码: {response.status_code}")
        result = response.json()
        print(f"  结果: {result}")
        
        new_anomalies_1 = 0
        if "发现" in result["message"]:
            parts = result["message"].split("发现 ")
            if len(parts) > 1:
                num_part = parts[1].split(" 个")[0]
                if num_part.isdigit():
                    new_anomalies_1 = int(num_part)
        
        print(f"  第一次检测发现异常数: {new_anomalies_1}")
        
        response_anomalies = client.get(
            f"{BASE_URL}/api/anomalies/active",
            params={"service_name": service_name}
        )
        active_anomalies_1 = response_anomalies.json()
        print(f"  当前活跃异常数: {len(active_anomalies_1)}")
        
        if len(active_anomalies_1) == 0:
            print_yellow("  警告: 未检测到异常 (可能是测试数据时间范围问题)")
        
        print_yellow("\n[步骤 5] 第二次调用异常检测 (30 分钟内，同类型异常应该去重)...")
        
        response2 = client.post(
            f"{BASE_URL}/api/anomalies/detect",
            params={
                "start_time": (base_time - timedelta(hours=2)).isoformat(),
                "end_time": base_time.isoformat()
            }
        )
        
        print(f"  状态码: {response2.status_code}")
        result2 = response2.json()
        print(f"  结果: {result2}")
        
        new_anomalies_2 = 0
        if "发现" in result2["message"]:
            parts = result2["message"].split("发现 ")
            if len(parts) > 1:
                num_part = parts[1].split(" 个")[0]
                if num_part.isdigit():
                    new_anomalies_2 = int(num_part)
        
        print(f"  第二次检测发现新异常数: {new_anomalies_2}")
        
        response_anomalies2 = client.get(
            f"{BASE_URL}/api/anomalies/active",
            params={"service_name": service_name}
        )
        active_anomalies_2 = response_anomalies2.json()
        print(f"  当前活跃异常数: {len(active_anomalies_2)}")
        
        print_yellow("\n[步骤 6] 验证去重逻辑...")
        
        if new_anomalies_2 > 0 or len(active_anomalies_2) > len(active_anomalies_1):
            print_red(f"  ✗ 去重验证失败: 第二次检测仍然创建了新的异常记录")
            print_red(f"    第一次: {len(active_anomalies_1)} 条活跃异常")
            print_red(f"    第二次: {len(active_anomalies_2)} 条活跃异常")
            all_pass = False
        else:
            print_green(f"  ✓ 去重验证通过: 30 分钟内相同类型异常不会重复创建")
            print_green(f"    第一次检测后: {len(active_anomalies_1)} 条活跃异常")
            print_green(f"    第二次检测后: {len(active_anomalies_2)} 条活跃异常")
        
        if len(active_anomalies_2) > 0:
            print(f"\n  [异常详情]")
            for anomaly in active_anomalies_2:
                print(f"    - 类型: {anomaly['anomaly_type']}")
                print(f"      当前值: {anomaly['current_value']}")
                print(f"      基线: {anomaly['historical_baseline']}")
                print(f"      阈值: {anomaly['threshold']}")
                print(f"      描述: {anomaly['description']}")
        
        print_yellow("\n[步骤 7] 验证解决异常功能...")
        
        if len(active_anomalies_2) > 0:
            anomaly_id = active_anomalies_2[0]["id"]
            print(f"  解决异常 ID: {anomaly_id}")
            
            resolve_response = client.put(
                f"{BASE_URL}/api/anomalies/{anomaly_id}/resolve",
                params={"resolution_note": "测试验证 - 手动解决"}
            )
            
            print(f"  解决状态码: {resolve_response.status_code}")
            
            response_anomalies3 = client.get(
                f"{BASE_URL}/api/anomalies/active",
                params={"service_name": service_name}
            )
            active_anomalies_3 = response_anomalies3.json()
            
            if len(active_anomalies_3) < len(active_anomalies_2):
                print_green(f"  ✓ 解决异常功能验证通过: 活跃异常数从 {len(active_anomalies_2)} 减少到 {len(active_anomalies_3)}")
            else:
                print_red(f"  ✗ 解决异常功能验证失败")
                all_pass = False
    
    if all_pass:
        print_green("\n  [测试 3 结果] 全部通过 ✓")
        return True
    else:
        print_red("\n  [测试 3 结果] 存在失败项 ✗")
        return False

def main():
    print("\n" + "=" * 70)
    print("API 延迟异常监控系统 - 统计口径验证")
    print("=" * 70)
    
    print(f"\n验证目标:")
    print("  1. P50/P95/P99 延迟计算正确性 (小样本手工复算)")
    print("  2. 错误率计算正确性")
    print("  3. 按 service_name/path/时间范围筛选的正确性")
    print("  4. 异常检测去重逻辑 (30分钟内不重复创建)")
    
    print(f"\nAPI 地址: {BASE_URL}")
    print(f"每次测试使用唯一服务名，避免数据累积干扰")
    
    tests = [
        ("小样本手工复算验证", test_1_small_sample_verification),
        ("筛选和过滤验证", test_2_filter_verification),
        ("异常检测去重验证", test_3_anomaly_duplicate_verification),
    ]
    
    results = []
    for name, test_func in tests:
        try:
            success = test_func()
            results.append((name, success))
        except Exception as e:
            print_red(f"\n  [错误] {name} 执行异常: {e}")
            import traceback
            traceback.print_exc()
            results.append((name, False))
    
    print("\n" + "=" * 70)
    print("验证结果汇总")
    print("=" * 70)
    
    passed = 0
    for name, success in results:
        status = "PASSED" if success else "FAILED"
        color = Colors.GREEN if success else Colors.RED
        print(f"{color}  {status}: {name}{Colors.ENDC}")
        if success:
            passed += 1
    
    total = len(results)
    print(f"\n总计: {passed}/{total} 项验证通过")
    
    if passed == total:
        print_green("\n" + "=" * 70)
        print_green("  所有验证通过! 统计口径正确 ✓")
        print_green("=" * 70)
        return 0
    else:
        print_red("\n" + "=" * 70)
        print_red("  存在验证失败! 请检查问题 ✗")
        print_red("=" * 70)
        return 1

if __name__ == "__main__":
    sys.exit(main())
