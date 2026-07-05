"""config 单元测试。"""

from __future__ import annotations

import pytest

from powerquant.config import Settings, get_settings
from powerquant.exceptions import ConfigError


def test_settings_requires_api_key(monkeypatch):
    monkeypatch.delenv("PQDS_API_KEY", raising=False)
    get_settings.cache_clear()
    with pytest.raises(ConfigError):
        Settings(api_key="")


def test_settings_strips_trailing_slash():
    s = Settings(
        api_key="pk_test",
        base_url="http://example.com/api/v1/",
    )
    assert s.base_url == "http://example.com/api/v1"


def test_settings_default_timeout():
    s = Settings(api_key="pk_test")
    assert s.timeout == 30.0
    assert s.max_retries == 3


def test_settings_invalid_timeout():
    with pytest.raises(Exception):
        Settings(api_key="pk_test", timeout=-1)


def test_get_settings_caches(monkeypatch):
    monkeypatch.setenv("PQDS_API_KEY", "pk_test_xxx")
    get_settings.cache_clear()
    s1 = get_settings()
    s2 = get_settings()
    assert s1 is s2
