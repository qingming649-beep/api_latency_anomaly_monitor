from pydantic_settings import BaseSettings
from typing import Optional

class Settings(BaseSettings):
    APP_NAME: str = "API 延迟异常监控系统"
    APP_VERSION: str = "1.0.0"
    DATABASE_URL: str = "sqlite:///./api_monitor.db"
    
    # ============================================================================
    # 异常判断规则说明
    # ============================================================================
    # 
    # 1. 延迟异常检测规则 (P99 延迟突增):
    #    - 基准数据: 过去 24 小时内该接口的历史数据
    #    - 检测条件: 当前时间窗口的 P99 延迟 > 历史 P99 延迟 × 阈值倍数
    #    - 阈值倍数: 默认 2.0 倍 (可通过 ANOMALY_THRESHOLD_P99_MULTIPLIER 配置)
    #    - 最小样本数: 至少需要 10 条历史数据才进行检测 (ANOMALY_MIN_SAMPLES)
    #    - 异常类型: latency_spike
    #
    # 2. 错误率异常检测规则:
    #    - 基准数据: 过去 24 小时内该接口的历史数据
    #    - 检测条件: 当前错误率 > max(历史错误率 × 阈值倍数, 最低阈值)
    #    - 阈值倍数: 默认 2.0 倍 (同 ANOMALY_THRESHOLD_P99_MULTIPLIER)
    #    - 最低阈值: 默认 5% (ERROR_RATE_THRESHOLD = 0.05)
    #    - 最小样本数: 同上，至少需要 10 条历史数据
    #    - 异常类型: error_rate_spike
    #
    # 3. 时间窗口说明:
    #    - 异常检测通常针对最近 10-60 分钟的数据窗口进行
    #    - 历史基准数据使用检测窗口之前的 24 小时数据
    #    - 同类型异常在 30 分钟内不会重复记录 (去重机制)
    #
    # 4. 异常状态管理:
    #    - 新检测到的异常标记为 is_resolved = False
    #    - 可通过 API 手动标记为已解决
    #    - 查询时可筛选已解决/未解决的异常
    #
    # 5. 百分位数计算方法:
    #    - 使用线性插值法计算百分位数
    #    - P50: 50% 延迟 (中位数)
    #    - P95: 95% 延迟 (95% 的请求快于该值)
    #    - P99: 99% 延迟 (99% 的请求快于该值，最严格的指标)
    #
    # ============================================================================
    
    ANOMALY_THRESHOLD_P99_MULTIPLIER: float = 2.0
    ANOMALY_MIN_SAMPLES: int = 10
    ERROR_RATE_THRESHOLD: float = 0.05
    
    class Config:
        env_file = ".env"

settings = Settings()
