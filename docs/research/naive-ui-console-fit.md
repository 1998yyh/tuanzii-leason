# Naive UI 能否撑起「高密度分组表格控制台」

- **调研日期**：2026-08-20
- **调研对象版本**：naive-ui 2.45.1（npm latest，与 GitHub main 一致）
- **关联 ticket**：`issues/0004-naive-ui-console-fit.md`（基线决策见 `issues/0002-console-rebuild-baseline.md`）
- **一句话结论**：**够用。** 分组表格的三要素（类目格 rowspan、字母徽章、指标列）都有官方 API 直接覆盖；Guardnet token 可通过 `GlobalThemeOverrides` 三层机制灌成单一 TS token 源；实测控制台组件集 gzip 约 194 KB、零独立 CSS 产物。

---

## 1. 暗黑主题对接：darkTheme + themeOverrides

### 1.1 机制（官方文档确认）

naive-ui 的主题入口是 `n-config-provider` 的两个 prop（来源：`demo/pages/docs/customize-theme/enUS/index.md`）：

- **`:theme="darkTheme"`** —— `darkTheme` 从 `naive-ui` 直接导入，传入后包裹区全部组件切暗黑；传 `undefined` 不影响子组件。配 `<n-global-style />` 可把 body 级样式（背景、字体）同步到 `document.body`。
- **`:theme-overrides`** —— 接受 `GlobalThemeOverrides` 类型（naive-ui 导出该 TS 类型），三层结构：

```ts
import type { GlobalThemeOverrides } from 'naive-ui'

const themeOverrides: GlobalThemeOverrides = {
  common: { primaryColor: '#8fb1ff' },          // 全局通用变量（design tokens）
  Button: { textColor: '#8fb1ff' },             // 组件级变量，覆盖 common 派生值
  DataTable: {                                   // peers：覆盖组件内部复用的子组件
    peers: { Empty: { textColor: '#a3a7b0' } }
  }
}
```

### 1.2 common 变量清单（源码确认）

`common` 可覆盖的变量共 131 个（来源：`src/_styles/common/dark.ts` + `_common.ts`，grep 键名得 131 个）。与 Guardnet 对接相关的关键键：

| common 键 | dark 默认值 | Guardnet 映射 |
|---|---|---|
| `bodyColor` | `rgb(16,16,20)` 派生 | `#000000`（`--page`） |
| `cardColor` | `rgb(24,24,28)` 派生 | `#0a0a0c`（`--surface`） |
| `primaryColor` / `primaryColorHover` / `primaryColorPressed` / `primaryColorSuppl` | `#63e2b7` 系 | `#8fb1ff` / `#b7caff` / 深一档 / `#1e3a8a` |
| `textColor1` / `textColor2` / `textColor3` | alpha 白派生 | `--ink #f7f7f8` / `--muted-strong #c9cbd1` / `--muted #a3a7b0` |
| `borderColor` / `dividerColor` | alpha 白派生 | `--line rgba(255,255,255,.11)` / `--line-soft` |
| `tableHeaderColor` / `tableColorHover` / `tableColorStriped` | alpha 白派生 | 冰蓝系淡叠加 |
| `fontFamily` / `fontFamilyMono` | `v-sans, system-ui…` | 门户 `--font-sans` 整条栈原样灌入 |
| `borderRadius` / `heightSmall/Medium/Large` | `3px` / `28/34/40px` | 按密度需要调 |

### 1.3 派生色规则：一个必须知道的坑（源码确认）

**覆盖 `common.primaryColor` 不会自动重算 `primaryColorHover` / `primaryColorPressed`。** 证据：

- `src/_styles/common/dark.ts` 里 hover/pressed 是硬编码字面量（`primaryHover: '#7fe7c4'` 等），构建期定死；
- `src/config-provider/src/ConfigProvider.ts` 全文 grep 无任何 `Hover`/`scaleColor`/`changeColor` 派生逻辑，overrides 只做 `merge`。

所以 accent 的三态（default/hover/pressed）必须在 token 源里**显式给齐**——好在项目调色板本来就有三级（`--accent` / `--accent-strong` / `--accent-deep`），直接映射即可。想程序化生成也可用 naive-ui 自己依赖的 `seemly`（`changeColor`/`scaleColor`，dark.ts 的 import 行可见），但手工给值更可控。

**反过来，组件级变量会从合并后的 common 重算**：`src/_mixins/use-theme.ts` L145-153 中每个组件的 `self` 是 `self(mergedCommon)` 函数，合并完 overrides 的 common 再喂进去。DataTable 的配色全部派生自 common（`src/data-table/styles/light.ts` L56-69：`tdColor: cardColor`、`thColor: composite(cardColor, tableHeaderColor)`、`tdColorHover: composite(cardColor, tableColorHover)`）——**改 `common.cardColor` 一处，全表的底/边/hover 色自动跟随**。

### 1.4 单一 token 源与现有 CSS 变量体系的共存

naive-ui 样式是 css-render 运行时挂载的 `.n-` 前缀类规则（`use-theme.ts` 的 `mountStyle`，挂进 `<head>` 的 `<style cssr-id>` 标签），**完全不读写 `:root` 上的项目自定义属性**——两套体系物理隔离，无覆盖战争。

推荐的单一 token 源形态：

```
src/theme/
├── tokens.ts        ← 唯一真相源：Guardnet 色板/字体/间距常量
├── overrides.ts     ← tokens → GlobalThemeOverrides（喂 n-config-provider）
└── css-vars.ts      ← tokens → :root CSS 变量注入（供徽章、辉光等手写元素）
```

`tokens.ts` 出一份数据，两路消费：naive 组件走 `theme-overrides`，手写元素（分组表格里的字母徽章、页面 radial-glow 背景）走 `:root` CSS 变量——与门户 `portal.css` 现有 token 同名同值，皮肤零漂移。组件内需要读回 naive 变量时用官方 `useThemeVars()` composable（`demo/pages/docs/theme/enUS/use-theme-vars.demo.vue`）。

入口接线（官方文档示例的 TS 版）：

```vue
<template>
  <n-config-provider :theme="darkTheme" :theme-overrides="overrides" :locale="zhCN" :date-locale="dateZhCN">
    <n-global-style />
    <router-view />
  </n-config-provider>
</template>

<script setup lang="ts">
import { darkTheme, zhCN, dateZhCN } from 'naive-ui'
import { overrides } from './theme/overrides'
</script>
```

---

## 2. Table 能力：对参考图逐项核对

参考图三要素 → `n-data-table` API 映射（来源：`src/data-table/demos/enUS/index.demo-entry.md` API 表 + 各 demo 源文件）：

### 2.1 类目格纵向合并（rowspan）—— 官方 API 直给

列定义上的 `rowSpan` / `colSpan` 回调（表头合并用 `titleColSpan`）：

```ts
const columns: DataTableColumns<Row> = [
  {
    title: '类目',
    key: 'cat',
    // 每组首行返回组大小即完成跨行合并
    rowSpan: (row, i) => (i % groupSize === 0 ? groupSize : 0)
  },
  // ...
]
```

- 官方示例 `merge-cell.demo.vue` 演示了 `rowSpan`/`colSpan`/`titleColSpan` 全组合。
- 内部机制（`src/data-table/src/TableParts/Body.tsx` L606/L814-869）：首个单元格声明 `rowSpan: 3` 后，后续被覆盖坐标记入 `cordToPass`，迭代到这些坐标直接 `return null` 不渲染——坐标驱动跳过，被覆盖行的回调返回值无所谓（返回 0 或 1 都行，惯用 0 表意）。
- **约束**：`virtual-scroll: true` 时 `rowSpan` 失效（API 文档原文）。控制台单页几十行的密度用不到虚拟滚动，无影响；真要上大列表时改用 tree/展开形态。
- **工程注意**：rowSpan 作用于当前展示数据，排序/过滤/分页后行序变化需按展示数据重算分组（回调参数就是展示态的 `rowData, rowIndex`，用 row key 预建分组大小表即可）；分组不要跨分页页（页面设计把 pageSize ≥ 最大组大小，或分组视图关分页）。

### 2.2 字母徽章 + 指标列 —— render 自定义渲染

- 列级 `render(rowData, rowIndex) => VNodeChild`（官方 demo 就是用 `h(NTag, …)` 渲染徽章的——merge-cell/size demo 里的 Tags 列即字母徽章同款写法）；
- 表级 `render-cell` 兜底（render-cell demo：空值统一渲染成灰字 Empty）；
- `cellProps(rowData, rowIndex)` 给单元格注 HTML 属性（自定义 class/样式挂 token CSS 变量的挂点）。
- 指标列就是普通列，`align: 'right'` + 等宽数字即可。

### 2.3 行分组、密度、状态件

| 需求 | API | 证据 |
|---|---|---|
| 密度 | `size: 'small'\|'medium'\|'large'`；更细可用 `DataTable` overrides 调 `thPaddingSmall`/`tdPaddingSmall` 等 14 个密度变量（默认 8px，可压到 4-6px） | `size.demo.vue`；`src/data-table/styles/_common.ts` |
| 行分组（备选形态） | 多级表头 `column.children`；树形数据 `children-key` + `expandable`；`summary` 行（自带 colSpan/rowSpan） | `group-header.demo.vue`；API 表 |
| 空态/加载态 | `#empty` 插槽、`loading` prop + `#loading` 插槽（2.34.0） | `empty.demo.vue`；API Slots 表 |
| 高密度外观 | `striped`、`bordered`、`single-line`、`max-height`（固定头）、`scroll-x`（固定列）、`row-class-name` | API Props 表 |

---

## 3. 工程面：Vite + TS + 按需引入 + 包体积

### 3.1 集成事实（package.json + 官方文档）

- `naive-ui@2.45.1` 的 `package.json`：`module: es/index.mjs`、`types: es/index.d.ts`、**`sideEffects: false`** —— 命名导入天然 tree-shake，不引插件也有按需效果（来源：npm registry / 仓库根 package.json）。
- 官方《Import on Demand》文档给三条路：命名导入直接 tree-shake；`create({ components: [...] })` 全局按需注册；`unplugin-vue-components` 的 `NaiveUiResolver` + `unplugin-auto-import` 全自动（Vite 配置示例文档里原样给出）。
- 无独立 CSS 文件——样式 CSS-in-JS 运行时挂载，产物里没有 `.css` asset，也就没有样式加载顺序/覆盖问题。
- TS 完备：`DataTableColumns<T>`、`GlobalThemeOverrides` 等泛型导出，官方 demo 全部 `lang="ts"`。
- SSR 支持存在但与本案无关（纯 SPA）。

### 3.2 实测包体积（本机第一手测量）

测量方法：`/tmp` 下新建最小 Vite 工程（Vite 8.2.2 + Vue 3.5.41 + naive-ui 2.45.1），`src/main.js` 命名导入控制台代表性组件集（NConfigProvider/NGlobalStyle/NMessageProvider/NLayout/NLayoutSider/NLayoutHeader/NMenu/**NDataTable**/NTag/NButton/NInput/NForm/NFormItem/NSelect/NModal/NSpace/NEmpty/NSpin/NBadge/NPagination/NDescriptions*/darkTheme/useMessage，含一次 `rowSpan` 分组表格渲染），`vite build` 产物：

| 产物 | min | gzip |
|---|---|---|
| 单 JS chunk（含 Vue 运行时，无代码分割） | 686 KB | **≈ 194 KB** |
| CSS 文件 | **0 个** | — |

判断：对「JWT 门后的站长控制台」，194 KB gzip 一次性加载完全可接受（门户访客站零依赖红线只管门户区，不约束服务区控制台）。路由级 `import()` 代码分割后首屏还能再降，但属于优化而非必要。

---

## 4. 结论与备选代价

**结论：Naive UI 够用，按基线决策（ticket 0002）推进，无需换库。**

核心理由：

1. 参考图分组表格 = `rowSpan` 回调 + `render` 徽章 + 普通指标列，三件套全是官方文档级能力，非 hack；
2. Guardnet token 经 `GlobalThemeOverrides.common`（131 变量）+ 组件层 + peers 层灌入，`self(mergedCommon)` 重算机制保证一处改色全库跟随；唯一坑（hover/pressed 派生色不自动重算）靠 token 源显式给齐三态消解；
3. `sideEffects: false` + 命名导入 tree-shake，实测 194 KB gzip、零 CSS 产物，Vite/TS 集成是文档默认路径。

备选简评（仅为记录，不采纳）：

- **Element Plus**：等价能力存在（`span-method: (data:{row,column,rowIndex,columnIndex}) => [rowspan,colspan] | {rowspan,colspan} | void`，来源 `element-plus/docs/en-US/component/table.md` L222/L293）。代价：换库直接推翻 ticket 0002 已锁的「单一组件库 = Naive UI」基线；其暗黑是 `html.dark` + CSS-vars 包的预生成方案，与本项目「token 灌入派生」的取向相反；体积更重且带独立 CSS 产物。
- **手搓 `<table>`**：rowspan 是原生 HTML 能力，视觉能做到。代价：排序/固定头/空态/加载态/键盘可访问性全自建，省下的 ~190 KB gzip 换成长期自维护成本；控制台六页都有表格变体，重复造轮子面大。

---

## 来源清单（全部一手）

| 论断 | 来源 |
|---|---|
| darkTheme / themeOverrides / peers / n-global-style / TS 用法 | naive-ui 仓库 `demo/pages/docs/customize-theme/enUS/index.md`（即官网 Customizing Theme 页源码） |
| useThemeVars | 仓库 `demo/pages/docs/theme/enUS/use-theme-vars.demo.vue` |
| 131 个 common 变量及 hover 硬编码 | 仓库 `src/_styles/common/dark.ts`、`_common.ts` |
| overrides 只 merge 不派生 | 仓库 `src/config-provider/src/ConfigProvider.ts`（grep 无派生逻辑） |
| 组件 self(mergedCommon) 重算 | 仓库 `src/_mixins/use-theme.ts` L138-153 |
| DataTable 颜色派生自 cardColor 等 | 仓库 `src/data-table/styles/light.ts` L56-69 |
| rowSpan/colSpan/render/size/empty/loading/virtual-scroll 约束 | 仓库 `src/data-table/demos/enUS/index.demo-entry.md` API 表 + `merge-cell/group-header/size/render-cell/empty` 各 demo |
| 被覆盖单元格跳过机制 | 仓库 `src/data-table/src/TableParts/Body.tsx` L606/L814-869 |
| 密度变量（tdPaddingSmall 等） | 仓库 `src/data-table/styles/_common.ts` |
| 按需引入三条路 | 仓库 `demo/pages/docs/import-on-demand/enUS/index.md` |
| sideEffects/ESM/类型入口 | naive-ui@2.45.1 `package.json`（npm registry + 仓库根） |
| 包体积 194 KB gzip | 本机实测：Vite 8.2.2 + Vue 3.5.41 + naive-ui 2.45.1 最小工程构建产物 |
| Element Plus span-method | element-plus 仓库 `docs/en-US/component/table.md` L222-226/L293 |
