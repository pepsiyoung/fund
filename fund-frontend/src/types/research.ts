export type TrendState =
  | 'OUTSIDE'
  | 'PREPARING'
  | 'CONFIRMED'
  | 'HOLDING'
  | 'COOLING'
  | 'EXITED'
  | 'EVENT_EXIT'

export interface DatasetStatus {
  status: string
  dataThrough: string | null
  dataVersion: string | null
  message: string | null
  updatedAt: string | null
}

export interface DashboardSummary {
  asOf: string | null
  universeCount: number
  eligibleCount: number
  activeCandidateCount: number
  stateCounts: Record<TrendState, number>
  dataset: DatasetStatus
}

export interface FundCandidate {
  fundCode: string
  name: string
  category: string
  fundManager: string | null
  weekDate: string
  state: TrendState
  stateReason: string
  adjustedNav: number
  return4w: number | null
  return13w: number | null
  return26w: number | null
  return52w: number | null
  currentDrawdown: number | null
  distance52wHigh: number | null
  researchScore: number | null
  ruleVersion: string
  safeM1Probability: number | null
  drawdown12Probability: number | null
  m2Probability: number | null
  m3Probability: number | null
  modelState: TrendState | null
  modelStateReason: string | null
  decisionSource: 'RULE' | 'MODEL'
  modelVersion: string | null
  topDrivers: ModelDriver[]
}

export interface ModelDriver {
  feature: string
  contribution: number
}

export interface ModelMetrics {
  sample_count?: number
  positive_count?: number
  safe_m1_precision?: number
  safe_m1_recall?: number
  rule_precision?: number
  rule_recall?: number
  precision_relative_improvement?: number | null
  brier_score?: number
  brier_relative_improvement?: number | null
  bootstrap_precision_delta_low_95?: number
  strategy?: { max_drawdown?: number; turnover?: number }
  rule_strategy?: { max_drawdown?: number; turnover?: number }
}

export interface ModelSummary {
  featureSampleCount: number
  auditedSampleCount: number
  matureSampleCount: number
  positiveSampleCount: number
  totalTrainingRuns: number
  successfulTrainingRuns: number
  activeTrainingRuns: number
  latestModel: {
    modelVersion: string
    status: 'SHADOW' | 'APPROVED' | 'REJECTED' | 'ARCHIVED'
    trainedThrough: string
    promotionEligible: boolean
    metrics: ModelMetrics
    createdAt: string
  } | null
}

export interface ModelTrainingRun {
  id: number
  status: 'QUEUED' | 'RUNNING' | 'SUCCESS' | 'FAILED'
  phase: string
  progressPercent: number
  currentStep: string | null
  minimumPositiveSamples: number
  sampleCount: number | null
  positiveSampleCount: number | null
  modelVersion: string | null
  metrics: ModelMetrics
  errorMessage: string | null
  requestedAt: string
  startedAt: string | null
  updatedAt: string
  finishedAt: string | null
}

export interface DataAcquisitionRun {
  id: number
  status: 'QUEUED' | 'RUNNING' | 'PAUSE_REQUESTED' | 'PAUSED' | 'SUCCESS' | 'FAILED'
  phase: string
  requestSource: 'MANUAL' | 'SCHEDULED'
  totalFunds: number
  processedFunds: number
  successFunds: number
  failedFunds: number
  rowsReceived: number
  rowsInserted: number
  rowsUpdated: number
  rowsUnchanged: number
  currentFundCode: string | null
  currentFundName: string | null
  earliestNavDate: string | null
  latestNavDate: string | null
  errorMessage: string | null
  requestedAt: string
  startedAt: string | null
  updatedAt: string
  finishedAt: string | null
}

export interface DataAcquisitionSummary {
  fundCount: number
  navRowCount: number
  metadataSnapshotCount: number
  revisionCount: number
  earliestNavDate: string | null
  latestNavDate: string | null
  lastCheckedAt: string | null
  schedule: string
  activeRun: DataAcquisitionRun | null
  latestRun: DataAcquisitionRun | null
}

export interface FundUniverseItem {
  fundCode: string
  name: string
  category: string
  inceptionDate: string | null
  fundManager: string | null
  fundCompany: string | null
  latestScaleCny: number | null
  subscriptionStatus: string | null
  redemptionStatus: string | null
  eligible: boolean
  eligibilityStatus: 'ELIGIBLE' | 'REJECTED' | 'INSUFFICIENT_DATA'
  eligibilityReason: string | null
}

export interface FundStateChange {
  fundCode: string
  name: string
  changeDate: string
  fromState: TrendState
  toState: TrendState
  changeReason: string
  ruleVersion: string
}

export interface FundRiskAlert {
  fundCode: string
  name: string
  navDate: string
  return1d: number | null
  return5d: number | null
  currentDrawdown: number | null
  volatility20d: number | null
  alertLevel: 'WATCH' | 'HIGH'
  alertReason: string
}

export interface FundSnapshot {
  weekDate: string
  adjustedNav: number
  return4w: number | null
  return13w: number | null
  return26w: number | null
  return52w: number | null
  currentDrawdown: number | null
  distance52wHigh: number | null
  ma13w: number | null
  ma26w: number | null
  ma52w: number | null
  state: TrendState
  stateReason: string
}

export interface FundDetail {
  fundCode: string
  name: string
  category: string
  primaryShareCode: string | null
  inceptionDate: string | null
  fundManager: string | null
  lifecycleStatus: string
  snapshots: FundSnapshot[]
}
