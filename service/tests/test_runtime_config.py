"""运行时 Agent 连接配置：密钥加密持久化与页面覆盖的契约。"""

from __future__ import annotations

from pathlib import Path

from cryptography.fernet import Fernet

from app.runtime_config import RuntimeConfigUpdate, get_runtime_config, update_runtime_config
from app.store import EventStore


def test_page_runtime_key_is_encrypted_and_overrides_environment(tmp_path: Path):
    """页面密钥不能以明文落 SQLite，且优先于旧环境变量。"""
    store = EventStore(tmp_path / "runtime.db")
    page_key = "sk-page-secret-value"
    env = {
        "RUNTIME_CONFIG_ENCRYPTION_KEY": Fernet.generate_key().decode(),
        "ANTHROPIC_API_KEY": "sk-env-secret-value",
    }

    saved = update_runtime_config(
        store,
        RuntimeConfigUpdate(
            api_key=page_key,
            replace_api_key=True,
            base_url="https://compatible.example.com/anthropic",
            model="claude-compatible-model",
        ),
        env=env,
    )

    assert saved.api_key == page_key
    assert saved.api_key_source == "page"
    assert saved.base_url == "https://compatible.example.com/anthropic"
    assert saved.model == "claude-compatible-model"
    assert store.get_setting("runtime:api_key") != page_key
    assert page_key not in (store.get_setting("runtime:api_key") or "")

    loaded = get_runtime_config(store, env=env)
    assert loaded.api_key == page_key
    assert loaded.api_key_source == "page"
