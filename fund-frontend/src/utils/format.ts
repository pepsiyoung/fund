import type { TagProps } from 'tdesign-vue-next'
import type { TrendState } from '@/types/research'

const stateLabels: Record<TrendState, string> = {
  OUTSIDE: '观察外',
  PREPARING: '蓄势',
  CONFIRMED: '确认',
  HOLDING: '持有',
  COOLING: '降温',
  EXITED: '退出',
  EVENT_EXIT: '事件退出',
}

const stateThemes: Record<TrendState, TagProps['theme']> = {
  OUTSIDE: 'default',
  PREPARING: 'primary',
  CONFIRMED: 'success',
  HOLDING: 'success',
  COOLING: 'warning',
  EXITED: 'danger',
  EVENT_EXIT: 'danger',
}

export function stateLabel(state: TrendState) {
  return stateLabels[state]
}

export function stateTheme(state: TrendState) {
  return stateThemes[state]
}

export function formatPercent(value: number | null | undefined) {
  if (value == null || Number.isNaN(value)) return '—'
  return `${value >= 0 ? '+' : ''}${(value * 100).toFixed(1)}%`
}

export function formatDate(value: string | null | undefined) {
  return value || '等待数据'
}
