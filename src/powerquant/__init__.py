"""PowerQuant — Claude Code 投资分析技能包。

给非专业用户使用的「AI 投资分析工作台」，基于 pqds 数据服务。

公共 API：
    - PqdsClient：HTTP 客户端
    - Settings：配置读取
    - indicators / stats / plotting / report：分析工具
"""

from powerquant.config import Settings, get_settings
from powerquant.exceptions import (
    PowerQuantError,
    ConfigError,
    NetworkError,
    DataError,
    ComputeError,
)
from powerquant.client import PqdsClient

__version__ = "0.1.0"
__all__ = [
    "Settings",
    "get_settings",
    "PqdsClient",
    "PowerQuantError",
    "ConfigError",
    "NetworkError",
    "DataError",
    "ComputeError",
    "__version__",
]
