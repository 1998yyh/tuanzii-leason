"""Seam 2 —— 渲染校验管线的三态分流（不重测 validate 本身，只测服务消费）。

fixture 用真实课程数据（courses/rag/ 16 章成品，天然 fixture），跑在临时目录拷贝上。
"""

from __future__ import annotations

import re
import shutil
import subprocess
from pathlib import Path

import pytest

from app.pipeline import Verdict, run_render_validate, run_validate

REPO_ROOT = Path(__file__).resolve().parent.parent.parent
RAG = REPO_ROOT / "courses" / "rag"


@pytest.fixture
def valid_course(tmp_path: Path) -> Path:
    """拷贝 rag 成品当合法课程（含 workspace——validate 的必需路径检查要查它）。"""
    if not RAG.is_dir():
        pytest.skip("fixture 课程 courses/rag/ 不存在（活课程可能被移动/改名）")
    dest = tmp_path / "rag"
    shutil.copytree(RAG, dest, ignore=shutil.ignore_patterns("quality"))
    return dest


def test_validate_valid_course_passes(valid_course: Path):
    """合法课程（exit 0，含 warning 也放行）→ PASS + contentHash + 报告落盘。"""
    outcome = run_validate(valid_course)
    assert outcome.verdict == Verdict.PASS
    assert outcome.exit_code == 0
    assert outcome.report_path is not None and outcome.report_path.is_file()
    # contentHash 是 phase-2 的绑定凭据：必须能从落盘报告里取到（sha256 = 64 hex）
    assert outcome.content_hash is not None
    assert re.fullmatch(r"[0-9a-f]{64}", outcome.content_hash)


def test_validate_broken_course_rejected(tmp_path: Path):
    """坏结构课程（exit 1，缺 workspace 必需路径）→ REJECT。"""
    broken = tmp_path / "broken"
    broken.mkdir()
    # course.json 合法到 render 能跑，但缺 workspace/ 规划文档 → STRUCTURE error
    (broken / "course.json").write_text(
        '{"title": "坏课", "subtitle": "", "description": "", "lessons": [], "modules": []}',
        encoding="utf-8",
    )
    outcome = run_validate(broken)
    assert outcome.verdict == Verdict.REJECT
    assert outcome.exit_code == 1


def test_validate_missing_root_is_runtime_error(tmp_path: Path):
    """course_root 不存在（validate 退出码 2）→ ERROR。"""
    outcome = run_validate(tmp_path / "nope")
    assert outcome.verdict == Verdict.ERROR
    assert outcome.exit_code == 2


def test_pipeline_render_crash_is_runtime_error(tmp_path: Path):
    """统一管线：render 先崩（course.json 坏 JSON）→ ERROR，不进 validate。"""
    bad = tmp_path / "badjson"
    bad.mkdir()
    (bad / "course.json").write_text("{oops", encoding="utf-8")
    outcome = run_render_validate(bad)
    assert outcome.verdict == Verdict.ERROR
    assert outcome.report_path is None


def test_pipeline_valid_course_end_to_end(valid_course: Path):
    """统一管线全链路：真实 rag → render 重渲 → validate → PASS + contentHash。"""
    outcome = run_render_validate(valid_course)
    assert outcome.verdict == Verdict.PASS
    assert outcome.content_hash is not None
    assert outcome.report_path is not None and outcome.report_path.is_file()


@pytest.mark.parametrize(
    "exploding",
    [
        subprocess.TimeoutExpired(cmd=["node"], timeout=1),
        FileNotFoundError("node 不在 PATH"),
    ],
    ids=["timeout", "node-missing"],
)
def test_pipeline_process_failures_converge_to_error(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, exploding: Exception
):
    """node 挂死/缺失等进程级故障 → 归入 ERROR 裁决，绝不炸出三态之外（稳定裁决承诺）。"""
    def boom(*args, **kwargs):
        raise exploding

    monkeypatch.setattr("app.pipeline.subprocess.run", boom)
    outcome = run_render_validate(tmp_path / "any-course")
    assert outcome.verdict == Verdict.ERROR
    assert outcome.report_path is None
