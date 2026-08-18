"""渲染校验管线：render.mjs 产 HTML → validate-course.mjs 结构硬卡 → 三态分流。

vendor 脚本当强契约黑盒消费（契约全文见 service/vendor/VENDOR.md）：
- validate 退出码 0 = 通过（含 warning）→ 放行
- validate 退出码 1 = 有 error → 打回返工
- validate 退出码 2 = 运行错误 → 报错误
- phase-1 报告落盘在 <course-root>/quality/，含 contentHash（phase-2 六维质检的
  绑定凭据：内容变则哈希变，哈希不一致则 phase-2 失效）
"""

from __future__ import annotations

import json
import subprocess
from dataclasses import dataclass
from enum import Enum
from pathlib import Path

VENDOR_DIR = Path(__file__).resolve().parent.parent / "vendor"
RENDER_MJS = VENDOR_DIR / "render.mjs"
VALIDATE_MJS = VENDOR_DIR / "validate-course.mjs"
# 报告相对路径（与 validate-course.mjs 的落盘位置约定一致）
REPORT_REL = Path("quality/phase-1-deterministic.json")
# node 子进程兜底超时：防止挂死拖垮常驻服务（正常渲染/校验远小于此值）
NODE_TIMEOUT_SECONDS = 120


class Verdict(str, Enum):
    """三态裁决：放行 / 打回 / 运行错误。"""

    PASS = "pass"
    REJECT = "reject"
    ERROR = "error"


@dataclass(frozen=True)
class ValidateOutcome:
    """一次管线裁决的结果。"""

    verdict: Verdict
    exit_code: int | None     # 触发裁决的 node 进程退出码；进程级故障（挂死/缺 node）为 None
    report_path: Path | None  # phase-1 报告落盘位置（没落盘时为 None）
    content_hash: str | None  # phase-2 绑定凭据（报告缺失/读不出时为 None）


def _run_node(script: Path, course_root: Path) -> subprocess.CompletedProcess | None:
    """跑一个 vendor node 脚本；进程级故障（挂死超时/缺 node）返回 None，不抛异常。"""
    try:
        return subprocess.run(
            ["node", str(script), str(course_root)],
            capture_output=True,
            text=True,
            timeout=NODE_TIMEOUT_SECONDS,
        )
    except (subprocess.TimeoutExpired, OSError):
        return None


def _read_content_hash(report_path: Path) -> str | None:
    """从落盘报告抽 contentHash；读不出不影响裁决（phase-2 拿不到凭据自会失效）。"""
    try:
        report = json.loads(report_path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return None
    value = report.get("contentHash")
    return value if isinstance(value, str) else None


def run_validate(course_root: Path) -> ValidateOutcome:
    """wrapper：固定命令行接口消费 validate-course.mjs 的退出码语义（0/1/2 强契约）。"""
    proc = _run_node(VALIDATE_MJS, course_root)
    if proc is None:
        return ValidateOutcome(Verdict.ERROR, None, None, None)
    if proc.returncode == 0:
        verdict = Verdict.PASS  # 含 warning 也放行
    elif proc.returncode == 1:
        verdict = Verdict.REJECT  # 有 error，打回返工
    else:
        verdict = Verdict.ERROR  # 退出码 2（运行错误）及任何意外退出码

    report_path = course_root / REPORT_REL
    if not report_path.is_file():
        return ValidateOutcome(verdict, proc.returncode, None, None)
    return ValidateOutcome(
        verdict, proc.returncode, report_path, _read_content_hash(report_path)
    )


def run_render(course_root: Path) -> subprocess.CompletedProcess | None:
    """跑 vendored render.mjs（md → HTML，含 vendor delta 的 course.js 行）。"""
    return _run_node(RENDER_MJS, course_root)


def run_render_validate(course_root: Path) -> ValidateOutcome:
    """统一管线入口：渲染 → 校验 → 三态裁决；渲染崩/挂死 = 运行错误。"""
    render = run_render(course_root)
    if render is None or render.returncode != 0:
        exit_code = None if render is None else render.returncode
        return ValidateOutcome(Verdict.ERROR, exit_code, None, None)
    return run_validate(course_root)
