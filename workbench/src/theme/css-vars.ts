import { tokens } from './tokens'

// tokens → :root CSS 变量（--tz-*）——手写元素（徽章、radial-glow 背景）的第二路消费
// 与 overrides.ts 同源；main.ts 在 mount 前调用一次，首帧不裸奔
export function injectCssVars(): void {
  const style = document.documentElement.style
  for (const [key, value] of Object.entries(tokens)) {
    style.setProperty(`--tz-${kebab(key)}`, value)
  }
}

// camelCase → kebab-case（accentStrong → accent-strong）
function kebab(key: string): string {
  return key.replace(/[A-Z]/g, (c) => `-${c.toLowerCase()}`)
}
