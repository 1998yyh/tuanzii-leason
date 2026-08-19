"""披露扫描（脚本硬规则段，22 号票）：成品正文不得出现内部黑话/字段/私有路径。

两段式的第一段——确定性关键词/路径扫描；第二段 agent 语境复核由闸门流程
（main 的 gate API）调 SDK 会话做误报剔除与漏报补充。
spec 的披露卫生规则：正文不得出现「内部资料 / 你提供 / 样章 / rubric / 质检 /
生成过程」等黑话与内部字段、私有路径——访客只见成品不见生产过程。
"""

from __future__ import annotations

import re
from pathlib import Path
from typing import Any

# 学生可见文件面（与 build.py 净化拷贝的白名单一致）
STUDENT_VISIBLE_PATTERNS = ("index.html", "lessons/*.html", "reference/*.html")

# 禁露模式：(规则名, 正则)。新黑话在此登记——扫描面只覆盖学生可见 HTML。
FORBIDDEN_PATTERNS: list[tuple[str, str]] = [
    ("黑话-内部资料", r"内部资料"),
    ("黑话-你提供", r"你(刚才)?提供"),
    ("黑话-样章", r"样章"),
    ("黑话-rubric", r"rubric|评价量规"),
    ("黑话-质检", r"质检|phase-[123]"),
    ("黑话-生成过程", r"生成过程|生成服务|生成任务"),
    ("内部文档名", r"MISSION\.md|COURSE-GENERATION-SPEC|COURSE-BLUEPRINT|NOTES\.md|learning-records"),
    ("私有路径", r"/Users/[^\s\"'<>]+|~/.agents|/home/[^\s\"'<>]+|\.claude/"),
]

_COMPILED = [(name, re.compile(pattern)) for name, pattern in FORBIDDEN_PATTERNS]


def _student_visible_files(course_root: Path) -> list[Path]:
    """枚举学生可见 HTML（存在才扫）。"""
    files: list[Path] = []
    for pattern in STUDENT_VISIBLE_PATTERNS:
        files.extend(course_root.glob(pattern))
    return sorted(f for f in files if f.is_file())


def scan_disclosure(course_root: Path) -> list[dict[str, Any]]:
    """扫学生可见文件，返回命中清单 [{file, line, snippet, rule}]。"""
    findings: list[dict[str, Any]] = []
    for path in _student_visible_files(course_root):
        try:
            lines = path.read_text(encoding="utf-8").splitlines()
        except OSError:
            continue
        for lineno, line in enumerate(lines, start=1):
            for rule_name, pattern in _COMPILED:
                if pattern.search(line):
                    findings.append(
                        {
                            "file": str(path.relative_to(course_root)),
                            "line": lineno,
                            "snippet": line.strip()[:160],
                            "rule": rule_name,
                        }
                    )
    return findings
