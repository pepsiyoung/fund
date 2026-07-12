import { request } from './http'
import type { DashboardSummary, FundCandidate, FundUniverseItem } from '@/types/research'

export function fetchDashboard() {
  return request<DashboardSummary>('/api/v1/research/dashboard')
}

export function fetchCandidates(limit = 20) {
  return request<FundCandidate[]>(`/api/v1/research/candidates?limit=${limit}`)
}

export function fetchUniverse() {
  return request<FundUniverseItem[]>('/api/v1/research/universe')
}
