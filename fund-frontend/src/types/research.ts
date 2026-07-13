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
