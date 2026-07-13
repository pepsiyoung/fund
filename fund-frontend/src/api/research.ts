import { request } from './http'
import type {
  DashboardSummary,
  FundCandidate,
  FundDetail,
  FundRiskAlert,
  FundStateChange,
  FundUniverseItem,
} from '@/types/research'

export function fetchDashboard() {
  return request<DashboardSummary>('/api/v1/research/dashboard')
}

export function fetchCandidates(limit = 20) {
  return request<FundCandidate[]>(`/api/v1/research/candidates?limit=${limit}`)
}

export function fetchUniverse() {
  return request<FundUniverseItem[]>('/api/v1/research/universe')
}

export function fetchStateChanges(limit = 20) {
  return request<FundStateChange[]>(`/api/v1/research/state-changes?limit=${limit}`)
}

export function fetchRiskAlerts(limit = 20) {
  return request<FundRiskAlert[]>(`/api/v1/research/risk-alerts?limit=${limit}`)
}

export function fetchFundDetail(fundCode: string) {
  return request<FundDetail>(`/api/v1/research/funds/${encodeURIComponent(fundCode)}`)
}
