// Guardnet 暗黑 token —— 单一真相源（与门户 portal.css / 课程 course.css 同名同值，皮肤零漂移）
// 一份 tokens 两路消费：overrides.ts（Naive 组件）+ css-vars.ts（手写元素）——改皮肤只动本文件
// accent 三态必须显式给齐：primaryColor 的 hover/pressed 不随 common 自动重算（0004 调研结论）
export const tokens = {
  page: '#000000',
  surfaceRaised: '#101014',
  surfaceSoft: '#15151b',
  ink: '#f7f7f8',
  mutedStrong: '#c9cbd1',
  muted: '#a3a7b0',
  line: 'rgba(255,255,255,.11)',
  lineStrong: 'rgba(126,166,255,.34)',
  accent: '#8fb1ff',
  accentStrong: '#b7caff',   // hover 态
  accentPressed: '#6f93e8',  // pressed 态
  accentDeep: '#1e3a8a',
  pageGlow: 'rgba(30,58,138,.18)',  // 页面径向光晕（登录页/壳背景 accentDeep 透明版）
  ok: '#7ee0a8',
  warn: '#f2c66b',
  bad: '#f28b8b',
  fontSans: 'Futura,"Avenir Next",Inter,ui-sans-serif,-apple-system,"PingFang SC","Microsoft YaHei",sans-serif',
  fontMono: 'ui-monospace,Menlo,monospace',
} as const
