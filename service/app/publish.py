"""发布原语（CVM 单一发布口）：build → dist 本地拷进 web 根 → 生成课 git commit+push。

三个依赖（build 命令 / web 根路径 / git remote）全部可注入，因此测试用临时目录 +
本地裸仓即可完整跑通，不碰真实生产。web 根更新走 staging 目录 + 两次原子 rename：
拷贝发生在独立 staging 目录，全部就绪后才切换，live 站点对 build 拆建窗口免疫。
"""

from __future__ import annotations

import os
import shutil
import subprocess
import sys
from dataclasses import dataclass
from pathlib import Path

# 默认 build 入口：repo 根下跑标准库零依赖的 build.py（cwd=repo_root）
DEFAULT_BUILD_CMD = [sys.executable, "build.py"]
# git 子进程兜底超时：防止网络 push 挂死拖垮调用方
GIT_TIMEOUT_SECONDS = 120
# 发布自动提交的 message 模板（服务自动提交，非人工）
COMMIT_MESSAGE = "chore(publish): 上架课程 {slug}（生成服务自动提交）"


class PublishError(Exception):
    """发布失败（build 崩 / git 崩 / 拷贝崩）；调用方决定重试或转人工。"""


@dataclass(frozen=True)
class PublishResult:
    """一次发布的结果。"""

    slug: str
    commit_sha: str   # 发布后的 repo HEAD（幂等重跑时即上一次的提交）
    web_root: Path


def _deploy_to_web_root(dist_dir: Path, web_root: Path) -> None:
    """dist/ 内容经 staging 目录全量替换 web 根（两次原子 rename，先备好再切换）。"""
    if not dist_dir.is_dir():
        raise PublishError(f"build 产物目录不存在：{dist_dir}")

    web_root.parent.mkdir(parents=True, exist_ok=True)
    staging = web_root.with_name(web_root.name + ".staging")
    old = web_root.with_name(web_root.name + ".old")
    # 清残留（上次发布被中断时可能留下 staging/old）
    shutil.rmtree(staging, ignore_errors=True)
    shutil.rmtree(old, ignore_errors=True)

    # 独立目录里备好全部内容，live 目录此时原封不动
    shutil.copytree(dist_dir, staging)
    if web_root.exists():
        os.replace(web_root, old)      # 原子挪走 live
    os.replace(staging, web_root)      # 原子上位
    shutil.rmtree(old, ignore_errors=True)


def _git(repo_root: Path, *args: str, check: bool = True) -> subprocess.CompletedProcess:
    """跑一条 git 命令；check=True 时非零退出抛 PublishError（diff --quiet 这类
    退出码即答案的命令传 check=False 自行判读）。"""
    proc = subprocess.run(
        ["git", "-C", str(repo_root), *args],
        capture_output=True,
        text=True,
        timeout=GIT_TIMEOUT_SECONDS,
    )
    if check and proc.returncode != 0:
        raise PublishError(f"git {' '.join(args)} 失败：{proc.stderr.strip()}")
    return proc


def _commit_and_push(repo_root: Path, slug: str, remote_url: str) -> str:
    """提交生成课 + courses.json 并 push 到注入的 remote；无变更时跳过 commit（幂等）。"""
    _git(repo_root, "add", f"courses/{slug}", "courses.json")
    # 有暂存变更才 commit；幂等重跑时内容一致、git 无 diff，commit 会报 nothing to commit
    if _git(repo_root, "diff", "--cached", "--quiet", check=False).returncode != 0:
        _git(repo_root, "commit", "-m", COMMIT_MESSAGE.format(slug=slug))
    branch = _git(repo_root, "rev-parse", "--abbrev-ref", "HEAD").stdout.strip()
    _git(repo_root, "push", remote_url, f"HEAD:refs/heads/{branch}")
    return _git(repo_root, "rev-parse", "HEAD").stdout.strip()


def publish(
    slug: str,
    *,
    repo_root: Path,
    web_root: Path,
    remote_url: str,
    build_cmd: list[str] | None = None,
) -> PublishResult:
    """发布一门已落盘的课程：build 净化 → 本地拷进 web 根 → git commit+push。

    幂等：同一 slug 连续跑两次不炸、结果一致（无变更时跳过 commit，push 是 no-op）。
    """
    cmd = build_cmd or DEFAULT_BUILD_CMD
    build = subprocess.run(
        cmd, cwd=repo_root, capture_output=True, text=True, timeout=300
    )
    if build.returncode != 0:
        raise PublishError(f"build 失败（exit {build.returncode}）：{build.stderr.strip()}")

    _deploy_to_web_root(repo_root / "dist", web_root)
    commit_sha = _commit_and_push(repo_root, slug, remote_url)
    return PublishResult(slug=slug, commit_sha=commit_sha, web_root=web_root)
