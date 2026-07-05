"""PowerQuant 异常层次。

所有 PowerQuant 抛出的错误都继承 PowerQuantError，便于上层统一捕获。
"""


class PowerQuantError(Exception):
    """所有 PowerQuant 错误的基类。"""


class ConfigError(PowerQuantError):
    """配置错误（API key 缺失、URL 格式错等）。"""


class NetworkError(PowerQuantError):
    """网络错误（连接失败、超时、5xx、限流耗尽等）。"""


class DataError(PowerQuantError):
    """数据错误（标的代码不存在、数据为空、字段缺失等）。"""


class ComputeError(PowerQuantError):
    """计算错误（协整数据不足、矩阵奇异、数值溢出等）。"""
