"""披露扫描（脚本硬规则段）的行为规格：成品正文不得出现黑话/内部字段/私有路径。"""

from __future__ import annotations

from pathlib import Path

from app.disclosure import scan_disclosure


def _course(tmp_path: Path, files: dict[str, str]) -> Path:
    root = tmp_path / "course"
    for rel, content in files.items():
        p = root / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(content, encoding="utf-8")
    return root


def test_clean_course_has_no_findings(tmp_path: Path):
    """干净课程：零命中。"""
    root = _course(
        tmp_path,
        {
            "index.html": "<html><body>欢迎来到课程</body></html>",
            "lessons/01.html": "<p>SQL 的连接查询从笛卡尔积讲起。</p>",
        },
    )
    assert scan_disclosure(root) == []


def test_slang_and_paths_are_caught(tmp_path: Path):
    """黑话、内部文档名、私有路径逐条命中：文件/行号/片段/规则齐全。"""
    root = _course(
        tmp_path,
        {
            "lessons/01.html": "<p>本章根据内部资料整理。</p>",
            "lessons/02.html": "<p>参考 rubric 评分标准，样章已通过质检。</p>",
            "reference/glossary.html": "<p>源自 MISSION.md 与 /Users/chief/notes</p>",
        },
    )
    findings = scan_disclosure(root)
    rules = {f["rule"] for f in findings}
    assert any("黑话-内部资料" in r for r in rules)
    assert any("黑话-rubric" in r for r in rules)
    assert any("黑话-样章" in r for r in rules)
    assert any("内部文档名" in r for r in rules)
    assert any("私有路径" in r for r in rules)
    for f in findings:
        assert f["file"] and f["line"] >= 1 and f["snippet"]
        assert f["file"].endswith(".html")


def test_workspace_and_plans_are_not_student_visible(tmp_path: Path):
    """只扫学生可见文件：workspace/、quality/、course.json 不在扫描面。"""
    root = _course(
        tmp_path,
        {
            "lessons/01.html": "<p>干净的正文</p>",
            "workspace/MISSION.md": "# 内部资料任务定义",
            "quality/phase-1-deterministic.md": "质检报告样章",
        },
    )
    assert scan_disclosure(root) == []
