"""Agent 提示词注册表：代码默认值 + 站长覆盖（settings 表）双层机制。

原散落在 main / batch_loop / supervisor 的生产提示词集中注册于此——站长在
「Agent 设置」页改的覆盖值落 settings 表（key = prompt:<NAME>），使用点一律
走 render_prompt 渲染：覆盖模板缺占位符翻车回落默认模板并打警告——一次手滑
不能废掉整条生产线，但错误必须喊出来（不静默吞错）。
"""

from __future__ import annotations

from app.store import EventStore

# 开课草案收敛 prompt（19 号票）：表单要素 → workspace/ 下的任务定义两件套
# （validate-course.mjs 的必需路径检查按 skill 布局要求 workspace/ 子目录）。
# 输出目录钉绝对路径：相对锚点「当前工作区」被 agent 误读成仓库根有过前科
# （course-86b8ab7e 把草案写进了 <repo>/workspace/），路径不给自由裁量权。
DRAFT_PROMPT = (
    "请读取 teach-yourself-skill 的 SKILL.md 及其任务定义相关参考，把站长在网页"
    "表单里填的开课要素收敛成两份草案文件。\n"
    "输出目录（绝对路径，必须写到此处，不要另选锚点）：{docs_dir}\n"
    "1. {docs_dir}/MISSION.md（任务定义）\n"
    "2. {docs_dir}/COURSE-GENERATION-SPEC.md（课程生成规格）\n"
    "表单要素（JSON）：{form_json}\n"
    "只写这两份草案文件，不要开始生成任何课程内容。写完用一句话汇报。"
)

# 整课规划 prompt（20 号票）：锁定后产 course.json + 蓝图（章列表的唯一来源）
PLAN_PROMPT = (
    "请读 {ws}/workspace/ 下的 MISSION.md 与 COURSE-GENERATION-SPEC.md，"
    "按 MISSION 的时长要求做出整课规划。输出位置（绝对路径，必须写到此处）：\n"
    "1. {ws}/course.json——顶层课程元数据，lessons 数组列出全部章节"
    "（每章 number/title/summary/href/markdown 路径，markdown 放 lessons/ 下）；\n"
    "2. {ws}/workspace/COURSE-BLUEPRINT.md（课程蓝图）。\n"
    "只做规划，不写任何章节正文。写完用一句话汇报总章数。"
)

# 章节写作会话的 prompt 模板（喂任务定义 + 本批章 + 已完成上下文）。
# 课程根钉绝对路径——相对锚点被 agent 误读有过前科（草案写进 repo 根 workspace/）。
WRITE_BATCH_PROMPT = (
    "继续按课程根下 workspace/ 里的 MISSION.md 与 COURSE-GENERATION-SPEC.md 生产课程。"
    "课程根（绝对路径，一切读写以此为准）：{course_root}\n"
    "已完成章节：{done_list}（伏笔与 NOTES 已在课程根 workspace/ 里，衔接它们）。"
    "本次只写以下章节的 Markdown 文件（路径按 course.json 的 markdown 字段，相对课程根解析）：\n{chapter_list}\n"
    "每章写完自检：示例可运行、与已完成章衔接、不引入未回收伏笔。"
    "只写这些章的 md，不要动其他文件，不要写 HTML（渲染由服务端管线负责）。"
)

# resume 续跑时的兜底指令（任务表存了开课 prompt 则用原 prompt，兜底才用这条）
RESUME_FALLBACK_PROMPT = "继续刚才的任务。"

# 默认值注册表（name → 代码默认模板；设置页与渲染的唯一真相源）
PROMPT_DEFAULTS: dict[str, str] = {
    "DRAFT_PROMPT": DRAFT_PROMPT,
    "PLAN_PROMPT": PLAN_PROMPT,
    "WRITE_BATCH_PROMPT": WRITE_BATCH_PROMPT,
    "RESUME_FALLBACK_PROMPT": RESUME_FALLBACK_PROMPT,
}

# 设置页展示元数据：label/description 给人看，placeholders 是渲染必需占位符
# （站长改模板时这些 {占位符} 必须保留，删了渲染翻车回落默认）
PROMPT_META: dict[str, dict] = {
    "DRAFT_PROMPT": {
        "label": "草案收敛",
        "description": "开课表单提交后，agent 把表单要素收敛成 MISSION.md 与 COURSE-GENERATION-SPEC.md 两份草案。",
        "placeholders": ["docs_dir", "form_json"],
    },
    "PLAN_PROMPT": {
        "label": "整课规划",
        "description": "草案锁定后，agent 读任务定义做出整课规划，产 course.json（章列表唯一来源）与课程蓝图。",
        "placeholders": ["ws"],
    },
    "WRITE_BATCH_PROMPT": {
        "label": "批次写作",
        "description": "批次生成循环里每一批的写作会话指令：喂任务定义、本批章清单与已完成章节上下文。",
        "placeholders": ["course_root", "done_list", "chapter_list"],
    },
    "RESUME_FALLBACK_PROMPT": {
        "label": "续跑兜底",
        "description": "服务重启自动 resume 时的兜底指令（任务表存了原始 prompt 则用原 prompt，本条只兜底）。",
        "placeholders": [],
    },
}


def get_prompt(store: EventStore, name: str) -> str:
    """读生效模板：settings 表有覆盖用覆盖，否则用代码默认。"""
    if name not in PROMPT_DEFAULTS:
        raise KeyError(f"未知提示词：{name}")
    override = store.get_setting(f"prompt:{name}")
    return override if override is not None else PROMPT_DEFAULTS[name]


def render_prompt(store: EventStore, name: str, **kwargs: object) -> str:
    """渲染生效模板。覆盖模板缺必需占位符/渲染翻车 → 回落默认模板 + 警告。

    占位符校验必须在 format 之前：删掉全部占位符的模板 format 不报错
    （无坑可填直接返回原串），静默漏填上下文比炸掉更可怕。
    """
    tpl = get_prompt(store, name)
    if tpl != PROMPT_DEFAULTS[name]:
        missing = [
            p for p in PROMPT_META[name]["placeholders"] if "{" + p + "}" not in tpl
        ]
        if missing:
            print(f"⚠️ 提示词 {name} 的站长覆盖模板缺占位符 {missing}，已回落代码默认模板")
            tpl = PROMPT_DEFAULTS[name]
    try:
        return tpl.format(**kwargs)
    except (KeyError, IndexError, ValueError) as e:
        if tpl == PROMPT_DEFAULTS[name]:
            raise  # 默认模板翻车是代码 bug，直接炸出来不兜底
        print(f"⚠️ 提示词 {name} 的站长覆盖模板渲染失败（{e}），已回落代码默认模板")
        return PROMPT_DEFAULTS[name].format(**kwargs)
