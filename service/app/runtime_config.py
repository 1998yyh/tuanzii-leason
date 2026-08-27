"""站长可改的 Agent 连接配置：加密持久化、校验与环境变量回退。

页面配置的密钥仅以 Fernet 密文落 SQLite；解密密钥只存在 systemd 的
EnvironmentFile。任务创建通过本模块取得一份快照，因此一次保存只影响后续会话。
"""

from __future__ import annotations

import os
from dataclasses import dataclass
from typing import Mapping
from urllib.parse import urlparse

from cryptography.fernet import Fernet, InvalidToken

from app.store import EventStore

RUNTIME_API_KEY = "runtime:api_key"
RUNTIME_BASE_URL = "runtime:base_url"
RUNTIME_MODEL = "runtime:model"
ENCRYPTION_KEY_ENV = "RUNTIME_CONFIG_ENCRYPTION_KEY"


class RuntimeConfigError(ValueError):
    """运行时配置无效或无法解密；端点层映射为用户可读的 422/503。"""


@dataclass(frozen=True)
class RuntimeConfig:
    """一份已解密、可直接注入新 SessionDriver 的有效配置快照。"""

    api_key: str | None
    api_key_source: str
    base_url: str | None
    model: str | None
    route_source: str


@dataclass(frozen=True)
class RuntimeConfigUpdate:
    """页面提交的连接配置。

    base_url/model 是一对全量值：都传 null 表示删页面覆盖并回退环境默认。
    replace_api_key 为真时，api_key 非空表示替换，null 表示删页面密钥覆盖。
    """

    base_url: str | None
    model: str | None
    api_key: str | None = None
    replace_api_key: bool = False


def public_runtime_config(config: RuntimeConfig) -> dict:
    """生成给控制台使用的安全视图，绝不把解密后的 API Key 放进响应。"""
    hint = None
    if config.api_key:
        hint = f"{config.api_key[:3]}…{config.api_key[-4:]}" if len(config.api_key) > 7 else "已配置"
    return {
        "api_key_configured": config.api_key is not None,
        "api_key_source": config.api_key_source,
        "api_key_hint": hint,
        "base_url": config.base_url,
        "model": config.model,
        "route_source": config.route_source,
    }


def _environment(env: Mapping[str, str] | None) -> Mapping[str, str]:
    return os.environ if env is None else env


def _optional_text(value: object, field: str) -> str | None:
    if value is None:
        return None
    if not isinstance(value, str):
        raise RuntimeConfigError(f"{field} 必须是字符串或 null")
    cleaned = value.strip()
    if not cleaned:
        return None
    return cleaned


def _validate_route(base_url: object, model: object) -> tuple[str | None, str | None]:
    """兼容端点与模型必须成对出现，且外部端点只能用 HTTPS。"""
    base = _optional_text(base_url, "base_url")
    selected_model = _optional_text(model, "model")
    if bool(base) != bool(selected_model):
        raise RuntimeConfigError("兼容端点与模型名必须同时填写，或同时清空")
    if base is None:
        return None, None

    parsed = urlparse(base)
    if not parsed.scheme or not parsed.netloc or parsed.query or parsed.fragment:
        raise RuntimeConfigError("base_url 必须是完整的 HTTP(S) 地址，且不能带查询参数")
    hostname = (parsed.hostname or "").lower()
    if parsed.scheme != "https" and hostname not in {"localhost", "127.0.0.1", "::1"}:
        raise RuntimeConfigError("外部兼容端点必须使用 HTTPS")
    if parsed.scheme not in {"http", "https"}:
        raise RuntimeConfigError("base_url 仅支持 http 或 https")
    return base.rstrip("/"), selected_model


def _cipher(env: Mapping[str, str]) -> Fernet:
    value = env.get(ENCRYPTION_KEY_ENV)
    if not value:
        raise RuntimeConfigError("服务器尚未配置运行时密钥保护项，请联系部署管理员")
    try:
        return Fernet(value.encode())
    except (TypeError, ValueError) as exc:
        raise RuntimeConfigError("服务器运行时密钥保护项无效，请联系部署管理员") from exc


def _read_page_api_key(store: EventStore, env: Mapping[str, str]) -> str | None:
    encrypted = store.get_setting(RUNTIME_API_KEY)
    if encrypted is None:
        return None
    try:
        return _cipher(env).decrypt(encrypted.encode()).decode()
    except (InvalidToken, UnicodeDecodeError) as exc:
        raise RuntimeConfigError("已保存的 API Key 无法解密，请重新在设置页保存") from exc


def get_runtime_config(
    store: EventStore, *, env: Mapping[str, str] | None = None
) -> RuntimeConfig:
    """读取页面覆盖，缺省时回退部署环境；永远返回成对的路由设置。"""
    selected_env = _environment(env)
    page_base = store.get_setting(RUNTIME_BASE_URL)
    page_model = store.get_setting(RUNTIME_MODEL)
    if page_base is not None or page_model is not None:
        base_url, model = _validate_route(page_base, page_model)
        route_source = "page"
    else:
        base_url, model = _validate_route(
            selected_env.get("DEMO_BASE_URL"), selected_env.get("DEMO_MODEL")
        )
        route_source = "environment" if base_url else "default"

    page_api_key = _read_page_api_key(store, selected_env)
    if page_api_key:
        api_key, api_key_source = page_api_key, "page"
    else:
        api_key = _optional_text(selected_env.get("ANTHROPIC_API_KEY"), "ANTHROPIC_API_KEY")
        api_key_source = "environment" if api_key else "missing"
    return RuntimeConfig(api_key, api_key_source, base_url, model, route_source)


def update_runtime_config(
    store: EventStore,
    update: RuntimeConfigUpdate,
    *,
    env: Mapping[str, str] | None = None,
) -> RuntimeConfig:
    """验证并原子更新页面覆盖；密钥只以加密形式进入 settings 表。"""
    selected_env = _environment(env)
    base_url, model = _validate_route(update.base_url, update.model)
    if base_url is None:
        store.delete_setting(RUNTIME_BASE_URL)
        store.delete_setting(RUNTIME_MODEL)
    else:
        store.set_setting(RUNTIME_BASE_URL, base_url)
        store.set_setting(RUNTIME_MODEL, model or "")

    if update.replace_api_key:
        api_key = _optional_text(update.api_key, "api_key")
        if api_key is None:
            store.delete_setting(RUNTIME_API_KEY)
        else:
            encrypted = _cipher(selected_env).encrypt(api_key.encode()).decode()
            store.set_setting(RUNTIME_API_KEY, encrypted)

    return get_runtime_config(store, env=selected_env)
