<script setup lang="ts">
import { computed } from 'vue'
import type { PrimaryTableCol } from 'tdesign-vue-next'
import { useRouter } from 'vue-router'

import type {
  DashboardSummary,
  FundCandidate,
  FundRiskAlert,
  FundStateChange,
  FundUniverseItem,
  TrendState,
} from '@/types/research'
import { formatDate, formatPercent, stateLabel, stateTheme } from '@/utils/format'

const props = defineProps<{
  dashboard: DashboardSummary | null
  candidates: FundCandidate[]
  universe: FundUniverseItem[]
  stateChanges: FundStateChange[]
  riskAlerts: FundRiskAlert[]
}>()
const router = useRouter()

const stateLegend: TrendState[] = ['PREPARING', 'CONFIRMED', 'HOLDING', 'COOLING', 'EXITED']
const stateExplanations: Record<TrendState, string> = {
  OUTSIDE: '尚未满足趋势研究条件，继续留在观察范围外。',
  PREPARING: '趋势正在改善并接近高位区，等待连续性和突破条件进一步确认。',
  CONFIRMED: '绝对收益、均线结构和高位突破同步成立，进入重点研究阶段。',
  HOLDING: '已经完成趋势确认，当前回撤和均线结构仍支持继续跟踪。',
  COOLING: '短期趋势转弱，暂停新增关注，等待趋势恢复或进一步退出。',
  EXITED: '收益或均线结构已经破坏，本轮趋势研究结束。',
  EVENT_EXIT: '基金经理、产品状态或申赎事件触发的非趋势退出。',
}
const topCandidates = computed(() => props.candidates.slice(0, 8))
const dataVersionShort = computed(() => {
  const version = props.dashboard?.dataset.dataVersion
  if (!version) return '暂无版本'
  return version.length > 24 ? `${version.slice(0, 21)}…` : version
})

const summaryCards = computed(() => [
  {
    label: '准入基金',
    value: props.dashboard?.eligibleCount ?? 0,
    suffix: '只',
    detail: `基金主体 ${props.dashboard?.universeCount ?? 0} 只`,
    tone: 'blue',
  },
  {
    label: '确认中',
    value: props.dashboard?.stateCounts.CONFIRMED ?? 0,
    suffix: '只',
    detail: '满足突破与绝对收益条件',
    tone: 'cyan',
  },
  {
    label: '持有中',
    value: props.dashboard?.stateCounts.HOLDING ?? 0,
    suffix: '只',
    detail: '趋势延续且回撤受控',
    tone: 'green',
  },
  {
    label: '降温中',
    value: props.dashboard?.stateCounts.COOLING ?? 0,
    suffix: '只',
    detail: '停止新增，等待恢复或退出',
    tone: 'orange',
  },
])

const columns: PrimaryTableCol<FundCandidate>[] = [
  { colKey: 'serial-number', title: '#', width: 56, align: 'center' },
  { colKey: 'fund', title: '基金', minWidth: 190 },
  { colKey: 'state', title: '状态', width: 92, align: 'center' },
  { colKey: 'return13w', title: '13周收益', width: 112, align: 'right' },
  { colKey: 'return26w', title: '26周收益', width: 112, align: 'right' },
  { colKey: 'currentDrawdown', title: '当前回撤', width: 108, align: 'right' },
  { colKey: 'distance52wHigh', title: '距52周高点', width: 124, align: 'right' },
  { colKey: 'fundManager', title: '基金经理', width: 120 },
  { colKey: 'stateReason', title: '状态依据', minWidth: 260, ellipsis: true },
]

const universeColumns: PrimaryTableCol<FundUniverseItem>[] = [
  { colKey: 'fund', title: '基金', minWidth: 200 },
  { colKey: 'eligibilityStatus', title: '准入结论', width: 112 },
  { colKey: 'inceptionDate', title: '成立日期', width: 112 },
  { colKey: 'latestScaleCny', title: '最新规模', width: 110, align: 'right' },
  { colKey: 'fundManager', title: '基金经理', width: 110 },
  { colKey: 'subscriptionStatus', title: '申购状态', width: 100 },
  { colKey: 'eligibilityReason', title: '判定依据', minWidth: 300, ellipsis: true },
]

function formatScale(value: number | null) {
  if (value == null) return '—'
  return `${(value / 100_000_000).toFixed(2)} 亿`
}

function eligibilityTheme(status: FundUniverseItem['eligibilityStatus']) {
  if (status === 'ELIGIBLE') return 'success'
  if (status === 'REJECTED') return 'danger'
  return 'warning'
}

function eligibilityLabel(status: FundUniverseItem['eligibilityStatus']) {
  return { ELIGIBLE: '已准入', REJECTED: '未准入', INSUFFICIENT_DATA: '数据不足' }[status]
}
</script>

<template>
  <section class="hero-panel">
    <div class="hero-copy">
      <span class="hero-kicker">本周研究概览</span>
      <h2>识别绝对收益趋势，<br />用回撤验证趋势质量。</h2>
      <p>系统每日同步净值，以周频状态机识别蓄势、确认、持有、降温与退出；所有结论均绑定数据版本和规则版本。</p>
    </div>
    <div class="hero-rule-grid">
      <div><span>M1</span><strong>26周 +20%</strong><small>中级趋势</small></div>
      <div><span>M2</span><strong>52周 +35%</strong><small>标准主升浪</small></div>
      <div><span>M3</span><strong>78周 +50%</strong><small>大级别主升浪</small></div>
    </div>
  </section>

  <section class="summary-grid">
    <t-card
      v-for="card in summaryCards"
      :key="card.label"
      :class="['summary-card', `tone-${card.tone}`]"
      :bordered="false"
    >
      <span class="summary-label">{{ card.label }}</span>
      <div class="summary-value"><strong>{{ card.value }}</strong><small>{{ card.suffix }}</small></div>
      <p>{{ card.detail }}</p>
    </t-card>
  </section>

  <section class="research-meta-bar" aria-label="状态说明与数据状态">
    <div class="state-legend-inline">
      <span class="meta-label">状态说明</span>
      <t-tooltip
        v-for="state in stateLegend"
        :key="state"
        :content="stateExplanations[state]"
        placement="top"
        :show-arrow="true"
      >
        <t-tag :theme="stateTheme(state)" variant="light" size="small" class="state-help-tag">
          {{ stateLabel(state) }}
        </t-tag>
      </t-tooltip>
    </div>
    <div class="dataset-inline">
      <span class="meta-label">数据</span>
      <t-tag
        :theme="dashboard?.dataset.status === 'READY' ? 'success' : 'warning'"
        variant="light"
        size="small"
      >
        {{ dashboard?.dataset.status || 'UNKNOWN' }}
      </t-tag>
      <span>{{ formatDate(dashboard?.dataset.dataThrough) }}</span>
      <span class="meta-separator">·</span>
      <t-tooltip :content="dashboard?.dataset.dataVersion || '暂无数据版本'">
        <span class="data-version-inline">{{ dataVersionShort }}</span>
      </t-tooltip>
    </div>
  </section>

  <section class="candidate-section">
    <t-card class="candidate-card candidate-card-full" :bordered="false">
      <template #header>
        <div class="section-heading">
          <div><span class="eyebrow">WEEKLY CANDIDATES</span><h3>主升趋势候选</h3></div>
          <div class="candidate-heading-actions">
            <t-tag theme="primary" variant="light">{{ candidates.length }} 只</t-tag>
            <t-button variant="text" theme="primary" @click="router.push({ name: 'candidates' })">
              查看全部 →
            </t-button>
          </div>
        </div>
      </template>
      <t-table
        v-if="topCandidates.length"
        class="desktop-research-table"
        row-key="fundCode"
        :data="topCandidates"
        :columns="columns"
        :hover="true"
        table-layout="auto"
      >
        <template #fund="{ row }"><div class="fund-cell"><router-link class="fund-name-link" :to="{ name: 'fund-detail', params: { fundCode: row.fundCode } }">{{ row.name }}</router-link><span>{{ row.fundCode }} · {{ row.category }}</span></div></template>
        <template #state="{ row }"><t-tag :theme="stateTheme(row.state)" variant="light">{{ stateLabel(row.state) }}</t-tag></template>
        <template #return13w="{ row }"><span class="metric-positive">{{ formatPercent(row.return13w) }}</span></template>
        <template #return26w="{ row }"><span class="metric-positive">{{ formatPercent(row.return26w) }}</span></template>
        <template #currentDrawdown="{ row }"><span class="metric-negative">{{ formatPercent(row.currentDrawdown) }}</span></template>
        <template #distance52wHigh="{ row }">{{ formatPercent(row.distance52wHigh) }}</template>
      </t-table>
      <div v-if="topCandidates.length" class="mobile-fund-list">
        <router-link
          v-for="fund in topCandidates"
          :key="fund.fundCode"
          class="mobile-fund-card"
          :to="{ name: 'fund-detail', params: { fundCode: fund.fundCode } }"
        >
          <div class="mobile-fund-head">
            <div><strong>{{ fund.name }}</strong><span>{{ fund.fundCode }} · {{ fund.category }}</span></div>
            <t-tag :theme="stateTheme(fund.state)" variant="light">{{ stateLabel(fund.state) }}</t-tag>
          </div>
          <dl class="mobile-fund-metrics">
            <div><dt>13周收益</dt><dd class="metric-positive">{{ formatPercent(fund.return13w) }}</dd></div>
            <div><dt>26周收益</dt><dd class="metric-positive">{{ formatPercent(fund.return26w) }}</dd></div>
            <div><dt>当前回撤</dt><dd class="metric-negative">{{ formatPercent(fund.currentDrawdown) }}</dd></div>
          </dl>
          <p>{{ fund.stateReason }}</p>
        </router-link>
      </div>
      <t-empty v-else title="暂无候选数据" description="完成基金主数据与复权净值导入后，候选会在这里生成。" class="empty-state" />
    </t-card>
  </section>

  <section class="change-grid">
    <t-card class="change-card" :bordered="false">
      <template #header>
        <div class="section-heading">
          <div><span class="eyebrow">STATE TIMELINE</span><h3>近期状态变化</h3></div>
          <t-tag theme="primary" variant="light">{{ stateChanges.length }} 条</t-tag>
        </div>
      </template>
      <div v-if="stateChanges.length" class="change-list">
        <div v-for="change in stateChanges.slice(0, 8)" :key="`${change.fundCode}-${change.changeDate}`" class="change-item">
          <div class="change-fund"><router-link class="fund-name-link" :to="{ name: 'fund-detail', params: { fundCode: change.fundCode } }">{{ change.name }}</router-link><span>{{ change.fundCode }} · {{ formatDate(change.changeDate) }}</span></div>
          <div class="state-flow">
            <t-tag :theme="stateTheme(change.fromState)" variant="light" size="small">{{ stateLabel(change.fromState) }}</t-tag>
            <span>→</span>
            <t-tag :theme="stateTheme(change.toState)" variant="light" size="small">{{ stateLabel(change.toState) }}</t-tag>
          </div>
          <span class="change-reason">{{ change.changeReason }}</span>
        </div>
      </div>
      <t-empty v-else title="暂无状态变化" description="完成首次正式周频发布后，这里会记录状态切换。" />
    </t-card>

    <t-card class="change-card" :bordered="false">
      <template #header>
        <div class="section-heading">
          <div><span class="eyebrow">DAILY RISK</span><h3>日频风险预警</h3></div>
          <t-tag :theme="riskAlerts.some((item) => item.alertLevel === 'HIGH') ? 'danger' : 'warning'" variant="light">{{ riskAlerts.length }} 条</t-tag>
        </div>
      </template>
      <div v-if="riskAlerts.length" class="change-list">
        <div v-for="alert in riskAlerts.slice(0, 8)" :key="alert.fundCode" class="change-item risk-item">
          <div class="change-fund"><router-link class="fund-name-link" :to="{ name: 'fund-detail', params: { fundCode: alert.fundCode } }">{{ alert.name }}</router-link><span>{{ alert.fundCode }} · {{ formatDate(alert.navDate) }}</span></div>
          <t-tag :theme="alert.alertLevel === 'HIGH' ? 'danger' : 'warning'" variant="light" size="small">{{ alert.alertLevel === 'HIGH' ? '高风险' : '关注' }}</t-tag>
          <div class="risk-metrics"><span>1日 {{ formatPercent(alert.return1d) }}</span><span>5日 {{ formatPercent(alert.return5d) }}</span><span>回撤 {{ formatPercent(alert.currentDrawdown) }}</span></div>
          <span class="change-reason">{{ alert.alertReason }}</span>
        </div>
      </div>
      <t-empty v-else title="当前无风险预警" description="每日任务会检查单日、5日跌幅和历史高点回撤。" />
    </t-card>
  </section>

  <t-card class="universe-card" :bordered="false">
    <template #header>
      <div class="section-heading">
        <div><span class="eyebrow">RESEARCH UNIVERSE</span><h3>研究样本池准入审计</h3></div>
        <t-tag theme="default" variant="light">规则 V1.0</t-tag>
      </div>
    </template>
    <t-table class="desktop-research-table" row-key="fundCode" :data="universe" :columns="universeColumns" :hover="true" table-layout="auto">
      <template #fund="{ row }"><div class="fund-cell"><router-link class="fund-name-link" :to="{ name: 'fund-detail', params: { fundCode: row.fundCode } }">{{ row.name }}</router-link><span>{{ row.fundCode }} · {{ row.category }}</span></div></template>
      <template #eligibilityStatus="{ row }"><t-tag :theme="eligibilityTheme(row.eligibilityStatus)" variant="light">{{ eligibilityLabel(row.eligibilityStatus) }}</t-tag></template>
      <template #inceptionDate="{ row }">{{ formatDate(row.inceptionDate) }}</template>
      <template #latestScaleCny="{ row }">{{ formatScale(row.latestScaleCny) }}</template>
    </t-table>
    <div class="mobile-fund-list mobile-universe-list">
      <router-link
        v-for="fund in universe"
        :key="fund.fundCode"
        class="mobile-fund-card"
        :to="{ name: 'fund-detail', params: { fundCode: fund.fundCode } }"
      >
        <div class="mobile-fund-head">
          <div><strong>{{ fund.name }}</strong><span>{{ fund.fundCode }} · {{ fund.category }}</span></div>
          <t-tag :theme="eligibilityTheme(fund.eligibilityStatus)" variant="light">{{ eligibilityLabel(fund.eligibilityStatus) }}</t-tag>
        </div>
        <dl class="mobile-fund-metrics">
          <div><dt>基金经理</dt><dd>{{ fund.fundManager || '—' }}</dd></div>
          <div><dt>最新规模</dt><dd>{{ formatScale(fund.latestScaleCny) }}</dd></div>
          <div><dt>申购状态</dt><dd>{{ fund.subscriptionStatus }}</dd></div>
        </dl>
        <p>{{ fund.eligibilityReason }}</p>
      </router-link>
    </div>
  </t-card>
</template>
