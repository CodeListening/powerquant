"""配置读取：从 .env 加载 pqds 连接信息。

使用 pydantic-settings 自动解析环境变量，缺失必填项时抛 ConfigError。
"""

from __future__ import annotations

from functools import lru_cache
from pathlib import Path

from pydantic import Field, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

from powerquant.exceptions import ConfigError


class Settings(BaseSettings):
    """PowerQuant 运行配置。

    所有字段都从环境变量读取，自动加载项目根目录的 .env 文件。
    """

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        env_prefix="PQDS_",
        case_sensitive=False,
        extra="ignore",
    )

    api_key: str = Field(..., description="pqds API key，形如 pk_xxx")
    base_url: str = Field(
        default="http://127.0.0.1:8000/api/v1",
        description="pqds 服务地址",
    )
    timeout: float = Field(default=30.0, gt=0, description="请求超时秒数")
    max_retries: int = Field(default=3, ge=0, le=10, description="5xx/429 重试次数")
    rate_limit_remaining_threshold: int = Field(
        default=5,
        ge=0,
        description="X-RateLimit-Remaining 低于此值时主动 sleep",
    )

    @field_validator("api_key")
    @classmethod
    def _validate_api_key(cls, v: str) -> str:
        if not v or not v.strip():
            raise ConfigError(
                "PQDS_API_KEY 未配置。请在项目根目录的 .env 文件中设置 PQDS_API_KEY=pk_xxx"
                "（key 从服务运营方获取）。可参考 .env.example。"
            )
        return v.strip()

    @field_validator("base_url")
    @classmethod
    def _strip_trailing_slash(cls, v: str) -> str:
        return v.rstrip("/")


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    """获取全局 Settings 单例（带缓存）。

    第一次调用时读取 .env；后续调用直接返回缓存。
    测试时可以调用 get_settings.cache_clear() 重置。
    """
    try:
        return Settings()
    except ConfigError:
        raise
    except Exception as e:  # pydantic ValidationError 等
        raise ConfigError(f"配置加载失败：{e}") from e


def find_project_root(start: Path | None = None) -> Path:
    """从 start 向上查找包含 .env 或 pyproject.toml 的目录。"""
    if start is None:
        start = Path.cwd()
    for p in [start, *start.parents]:
        if (p / ".env").exists() or (p / "pyproject.toml").exists():
            return p
    return start
