import { request } from './http'
import type {
  DashboardSummary,
  FundCandidate,
  FundDetail,
  FundRiskAlert,
  FundStateChange,
  FundUniverseItem,
  ModelSummary,
  ModelTrainingRun,
  DataAcquisitionRun,
  DataAcquisitionSummary,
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

export function fetchModelSummary() {
  return request<ModelSummary>('/api/v1/research/models/summary')
}

export function fetchModelTrainingRuns(limit = 20) {
  return request<ModelTrainingRun[]>(`/api/v1/research/models/training-runs?limit=${limit}`)
}

export function startModelTraining(minimumPositiveSamples = 200) {
  return request<ModelTrainingRun>('/api/v1/research/models/training-runs', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ minimumPositiveSamples }),
  })
}

export function fetchDataAcquisitionSummary() {
  return request<DataAcquisitionSummary>('/api/v1/research/models/data-acquisition/summary')
}

export function fetchDataAcquisitionRuns(limit = 20) {
  return request<DataAcquisitionRun[]>(`/api/v1/research/models/data-acquisition/runs?limit=${limit}`)
}

export function startDataAcquisition() {
  return request<DataAcquisitionRun>('/api/v1/research/models/data-acquisition/runs', { method: 'POST' })
}

export function pauseDataAcquisition(id: number) {
  return request<DataAcquisitionRun>(`/api/v1/research/models/data-acquisition/runs/${id}/pause`, { method: 'POST' })
}

export function resumeDataAcquisition(id: number) {
  return request<DataAcquisitionRun>(`/api/v1/research/models/data-acquisition/runs/${id}/resume`, { method: 'POST' })
}
