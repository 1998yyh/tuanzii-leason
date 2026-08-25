import type { GlobalThemeOverrides } from 'naive-ui'
import { tokens } from './tokens'

// tokens → GlobalThemeOverrides（喂 n-config-provider；组件色随 common 重算）
// 坑已规避：primaryColor 的 hover/pressed 不自动派生，这里显式给齐三态
export const overrides: GlobalThemeOverrides = {
  common: {
    bodyColor: tokens.page,
    cardColor: tokens.surfaceRaised,
    primaryColor: tokens.accent,
    primaryColorHover: tokens.accentStrong,
    primaryColorPressed: tokens.accentPressed,
    primaryColorSuppl: tokens.accentDeep,
    textColor1: tokens.ink,
    textColor2: tokens.mutedStrong,
    textColor3: tokens.muted,
    borderColor: tokens.line,
    dividerColor: tokens.line,
    borderRadius: '10px',
    fontFamily: tokens.fontSans,
    fontFamilyMono: tokens.fontMono,
  },
  DataTable: {
    peers: {
      Empty: { textColor: tokens.muted },
    },
  },
}
