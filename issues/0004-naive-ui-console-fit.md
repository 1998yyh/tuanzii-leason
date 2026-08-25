---
id: 4
title: Naive UI 暗黑 token 对接与分组表格能力调研
status: closed
labels: [wayfinder:research]
parent: 1
blocked_by: []
assignee: research-agent（2026-08-20 绘图会话放出）
---

## Question

Naive UI 撑不撑得起「高密度分组表格控制台」这个定位：

1. **暗黑主题对接**：darkTheme + themeOverrides 机制，把 Guardnet token（纯黑 `#000` 底、冰蓝 `#8fb1ff` accent）灌成单一 token 源的具体路径；与现有 CSS 变量体系怎么共存
2. **Table 能力**：类目格纵向合并（参考图左侧 rowspan 效果）、行分组、密度调节（size/紧凑型）、单元格自定义渲染、空态/加载态
3. **工程面**：Vite + TS 集成、按需引入与包体积、SSR 无关（纯 SPA）
4. **结论**：够用 / 不够用；不够用则简评备选（Element Plus 的 span-method、手搓 table）各自代价

发现落 `docs/research/naive-ui-console-fit.md`，resolution 评论回链该文件。

## Resolution

够用：rowSpan/render/size 三件套官方 API 直给，Guardnet token 经 GlobalThemeOverrides 三层灌入可成单一源（唯一坑：hover/pressed 派生色不随 primaryColor 重算，需显式给齐三态），实测控制台组件集 gzip 约 194 KB、零 CSS 产物——按基线推进，不换库。详见 [docs/research/naive-ui-console-fit.md](../docs/research/naive-ui-console-fit.md)。
