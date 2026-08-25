import { describe, expect, it } from 'vitest'
import { tokens } from '../src/theme/tokens'
import { overrides } from '../src/theme/overrides'
import { injectCssVars } from '../src/theme/css-vars'

// 0009 机器把守：token 单源的三态完整性 / 两路消费同源性
describe('Guardnet token 单源', () => {
  it('accent 三态显式给齐（派生色不自动重算，缺一个就是裸奔）', () => {
    expect(tokens.accent).toBe('#8fb1ff')
    expect(tokens.accentStrong).toBe('#b7caff')
    expect(tokens.accentPressed).toBe('#6f93e8')
  })

  it('overrides 与 tokens 同源（皮肤零漂移：primaryColor 三态直引 token）', () => {
    const common = overrides.common!
    expect(common.primaryColor).toBe(tokens.accent)
    expect(common.primaryColorHover).toBe(tokens.accentStrong)
    expect(common.primaryColorPressed).toBe(tokens.accentPressed)
    expect(common.bodyColor).toBe(tokens.page)
  })

  it('css-vars 第二路消费：injectCssVars 把 token 注入 :root（camelCase → kebab-case）', () => {
    injectCssVars()
    const style = document.documentElement.style
    expect(style.getPropertyValue('--tz-accent')).toBe(tokens.accent)
    expect(style.getPropertyValue('--tz-page')).toBe(tokens.page)
    expect(style.getPropertyValue('--tz-line')).toBe(tokens.line)
    expect(style.getPropertyValue('--tz-accent-strong')).toBe(tokens.accentStrong)
  })
})
