"""Seam 1 —— 发布原语纯函数核（回归风险最高的面）。

测试环境全在临时目录：mini repo（真 build.py + rag 真课 fixture）+ 临时 web 根 +
本地裸仓当 origin stub。真 repo 零副作用（验收：测试后工作区 git status 干净）。
"""

from __future__ import annotations

import hashlib
import shutil
import subprocess
from pathlib import Path

import pytest

from app.publish import PublishResult, publish

REPO_ROOT = Path(__file__).resolve().parent.parent.parent
RAG = REPO_ROOT / "courses" / "rag"


def _git(cwd: Path, *args: str) -> subprocess.CompletedProcess:
    return subprocess.run(
        ["git", "-C", str(cwd), *args], capture_output=True, text=True
    )


@pytest.fixture
def mini_repo(tmp_path: Path) -> Path:
    """临时 mini repo：真 build.py + 门户文件 + rag 全课（含 workspace/quality 副产物，
    正好当净化规则的证明材料）。"""
    if not RAG.is_dir():
        pytest.skip("fixture 课程 courses/rag/ 不存在")
    repo = tmp_path / "repo"
    (repo / "courses").mkdir(parents=True)
    shutil.copy2(REPO_ROOT / "build.py", repo / "build.py")
    for name in ("index.html", "portal.css", "portal.js"):
        shutil.copy2(REPO_ROOT / name, repo / name)
    shutil.copytree(RAG, repo / "courses" / "rag")
    _git(repo, "init", "-b", "main")
    _git(repo, "config", "user.name", "publish-test")
    _git(repo, "config", "user.email", "publish@test.local")
    _git(repo, "add", "-A")
    _git(repo, "commit", "-m", "init: fixture")
    return repo


@pytest.fixture
def bare_origin(tmp_path: Path) -> Path:
    """本地裸仓当 origin stub（不碰网络）。"""
    bare = tmp_path / "origin.git"
    _git(tmp_path, "init", "--bare", "-b", "main", str(bare))
    return bare


def test_publish_full_flow(mini_repo: Path, bare_origin: Path, tmp_path: Path):
    """全链发布：build 净化产物落 web 根、副产物不混入、提交 SHA 进裸仓。"""
    web_root = tmp_path / "web" / "tuanzii"
    result = publish(
        "rag",
        repo_root=mini_repo,
        web_root=web_root,
        remote_url=str(bare_origin),
    )
    assert isinstance(result, PublishResult)
    assert result.commit_sha, "发布必须产生提交"

    # web 根：门户四件套 + 课程净化产物
    for name in ("index.html", "portal.css", "portal.js", "courses.json"):
        assert (web_root / name).is_file(), f"web 根缺 {name}"
    course_web = web_root / "courses" / "rag"
    assert (course_web / "index.html").is_file()
    assert (course_web / "lessons").is_dir()
    # 净化规则：副产物一个不混入
    assert not (course_web / "workspace").exists()
    assert not (course_web / "quality").exists()
    assert not list(course_web.joinpath("lessons").glob("*.md"))
    assert not list(course_web.glob(".teach-yourself*"))
    # staging/old 残留不留
    assert not (web_root.parent / "tuanzii.staging").exists()
    assert not (web_root.parent / "tuanzii.old").exists()

    # 提交 SHA 存在于裸仓
    cat = _git(bare_origin, "cat-file", "-e", f"{result.commit_sha}^{{commit}}")
    assert cat.returncode == 0, "提交 SHA 不在裸仓里"


def _tree_snapshot(root: Path) -> dict[str, str]:
    """目录树快照：相对路径 → 文件内容哈希（幂等一致性比对用）。"""
    snap: dict[str, str] = {}
    for path in sorted(root.rglob("*")):
        if path.is_file():
            rel = str(path.relative_to(root))
            snap[rel] = hashlib.sha256(path.read_bytes()).hexdigest()
    return snap


def test_publish_idempotent(mini_repo: Path, bare_origin: Path, tmp_path: Path):
    """幂等：同一 slug 连续两次 publish 不炸，web 根内容一致、HEAD 不漂移。"""
    web_root = tmp_path / "web" / "tuanzii"
    first = publish(
        "rag", repo_root=mini_repo, web_root=web_root, remote_url=str(bare_origin)
    )
    snap_first = _tree_snapshot(web_root)

    second = publish(
        "rag", repo_root=mini_repo, web_root=web_root, remote_url=str(bare_origin)
    )
    assert second.commit_sha == first.commit_sha, "无变更重跑不应产生新提交"
    assert _tree_snapshot(web_root) == snap_first, "web 根内容应与首次发布一致"


def test_publish_replaces_stale_web_root(mini_repo: Path, bare_origin: Path, tmp_path: Path):
    """web 根走全量替换：残留的旧文件（比如下架课程的页面）发布后必须消失。"""
    web_root = tmp_path / "web" / "tuanzii"
    web_root.mkdir(parents=True)
    stale = web_root / "courses" / "ghost"
    stale.mkdir(parents=True)
    (stale / "index.html").write_text("<html>下架课残留</html>", encoding="utf-8")

    publish(
        "rag", repo_root=mini_repo, web_root=web_root, remote_url=str(bare_origin)
    )
    assert not stale.exists(), "staging 全量替换语义：旧内容不该幸存"
