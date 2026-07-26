<script setup lang="ts">
import { computed } from 'vue'
import type { PrimaryTableCol } from 'tdesign-vue-next'
import { useRoute, useRouter } from 'vue-router'

import type { DashboardSummary, FundCandidate, FundUniverseItem, TrendState } from '@/types/research'
import { formatPercent, stateLabel, stateTheme } from '@/utils/format'

const props = defineProps<{
  dashboard: DashboardSummary | null
  candidates: FundCandidate[]
  universe: FundUniverseItem[]
}>()

const route = useRoute()
const router = useRouter()

const keyword = computed({
  get: () => String(route.query.q || ''),
  set: (value: string) => updateQuery({ q: value || undefined }),
})
const selectedState = computed<'ALL' | TrendState>({
  get: () => {
    const state = String(route.query.state || 'ALL') as 'ALL' | TrendState
    return stateOptions.some((option) => option.value === state) ? state : 'ALL'
  },
  set: (value) => updateQuery({ state: value === 'ALL' ? undefined : value }),
})
const stateOptions: Array<{ label: string; value: 'ALL' | TrendState }> = [
  { label: '全部状态', value: 'ALL' },
  { label: '确认', value: 'CONFIRMED' },
  { label: '持有', value: 'HOLDING' },
  { label: '蓄势', value: 'PREPARING' },
  { label: '降温', value: 'COOLING' },
]

const filteredCandidates = computed(() => {
  const search = keyword.value.trim().toLowerCase()
  return props.candidates.filter((fund) => {
    const matchesState = selectedState.value === 'ALL' || fund.state === selectedState.value
    const matchesSearch =
      !search ||
      fund.name.toLowerCase().includes(search) ||
      fund.fundCode.toLowerCase().includes(search) ||
      (fund.fundManager || '').toLowerCase().includes(search)
    return matchesState && matchesSearch
  })
})

const columns: PrimaryTableCol<FundCandidate>[] = [
  { colKey: 'serial-number', title: '#', width: 56, align: 'center' },
  { colKey: 'fund', title: '基金', minWidth: 210, fixed: 'left' },
  { colKey: 'state', title: '当前状态', width: 100, align: 'center' },
  { colKey: 'researchScore', title: '研究评分', width: 100, align: 'right' },
  { colKey: 'safeM1Probability', title: '安全M1概率', width: 120, align: 'right' },
  { colKey: 'drawdown12Probability', title: '12%回撤概率', width: 125, align: 'right' },
  { colKey: 'modelState', title: '模型状态', width: 110, align: 'center' },
  { colKey: 'return4w', title: '4周收益', width: 105, align: 'right' },
  { colKey: 'return13w', title: '13周收益', width: 105, align: 'right' },
  { colKey: 'return26w', title: '26周收益', width: 105, align: 'right' },
  { colKey: 'return52w', title: '52周收益', width: 105, align: 'right' },
  { colKey: 'currentDrawdown', title: '当前回撤', width: 105, align: 'right' },
  { colKey: 'distance52wHigh', title: '距52周高点', width: 120, align: 'right' },
  { colKey: 'fundManager', title: '基金经理', width: 110 },
  { colKey: 'stateReason', title: '状态依据', minWidth: 300, ellipsis: true },
]

function resetFilters() {
  void router.replace({ name: 'candidates', query: {} })
}

function updateQuery(patch: Record<string, string | undefined>) {
  const query = { ...route.query, ...patch }
  Object.keys(query).forEach((key) => query[key] == null && delete query[key])
  void router.replace({ name: 'candidates', query })
}
</script>

<template>
  <section class="page-intro candidate-intro">
    <div>
      <span class="eyebrow">WEEKLY CANDIDATE WORKBENCH</span>
      <h2>主升候选池</h2>
      <p>仅展示已通过样本池准入，并处于蓄势、确认、持有或降温状态的基金。</p>
    </div>
    <div class="candidate-intro-stats">
      <div><span>活跃候选</span><strong>{{ candidates.length }}</strong></div>
      <div><span>确认 / 持有</span><strong>{{ (dashboard?.stateCounts.CONFIRMED ?? 0) + (dashboard?.stateCounts.HOLDING ?? 0) }}</strong></div>
      <div><span>决策模式</span><strong>{{ candidates.some((fund) => fund.decisionSource === 'MODEL') ? 'MODEL' : 'RULE + SHADOW' }}</strong></div>
    </div>
  </section>

  <t-card class="candidate-workbench" :bordered="false">
    <div class="candidate-toolbar">
      <div class="candidate-filters">
        <t-input v-model="keyword" placeholder="搜索基金名称、代码或基金经理" clearable class="candidate-search" />
        <t-radio-group v-model="selectedState" variant="default-filled">
          <t-radio-button v-for="option in stateOptions" :key="option.value" :value="option.value">{{ option.label }}</t-radio-button>
        </t-radio-group>
      </div>
      <div class="candidate-result-count">
        <span>筛选结果</span><strong>{{ filteredCandidates.length }}</strong><span>只</span>
        <t-button variant="text" theme="primary" @click="resetFilters">重置</t-button>
      </div>
    </div>

    <t-table v-if="filteredCandidates.length" class="desktop-research-table" row-key="fundCode" :data="filteredCandidates" :columns="columns" :hover="true" :stripe="true" table-layout="auto">
      <template #fund="{ row }"><div class="fund-cell"><router-link class="fund-name-link" :to="{ name: 'fund-detail', params: { fundCode: row.fundCode } }">{{ row.name }}</router-link><span>{{ row.fundCode }} · {{ row.category }}</span></div></template>
      <template #state="{ row }"><t-tag :theme="stateTheme(row.state)" variant="light">{{ stateLabel(row.state) }}</t-tag></template>
      <template #researchScore="{ row }"><strong class="score-value">{{ row.researchScore?.toFixed(1) ?? '—' }}</strong></template>
      <template #safeM1Probability="{ row }"><strong class="score-value">{{ formatPercent(row.safeM1Probability) }}</strong></template>
      <template #drawdown12Probability="{ row }"><span class="metric-negative">{{ formatPercent(row.drawdown12Probability) }}</span></template>
      <template #modelState="{ row }">
        <t-tooltip v-if="row.modelState" :content="row.modelStateReason || ''">
          <t-tag :theme="stateTheme(row.modelState)" variant="outline">{{ stateLabel(row.modelState) }}</t-tag>
        </t-tooltip>
        <span v-else>—</span>
      </template>
      <template #return4w="{ row }">{{ formatPercent(row.return4w) }}</template>
      <template #return13w="{ row }"><span class="metric-positive">{{ formatPercent(row.return13w) }}</span></template>
      <template #return26w="{ row }"><span class="metric-positive">{{ formatPercent(row.return26w) }}</span></template>
      <template #return52w="{ row }">{{ formatPercent(row.return52w) }}</template>
      <template #currentDrawdown="{ row }"><span class="metric-negative">{{ formatPercent(row.currentDrawdown) }}</span></template>
      <template #distance52wHigh="{ row }">{{ formatPercent(row.distance52wHigh) }}</template>
    </t-table>

    <div v-if="filteredCandidates.length" class="mobile-fund-list candidate-mobile-list">
      <router-link
        v-for="fund in filteredCandidates"
        :key="fund.fundCode"
        class="mobile-fund-card"
        :to="{ name: 'fund-detail', params: { fundCode: fund.fundCode } }"
      >
        <div class="mobile-fund-head">
          <div><strong>{{ fund.name }}</strong><span>{{ fund.fundCode }} · {{ fund.category }}</span></div>
          <t-tag :theme="stateTheme(fund.state)" variant="light">{{ stateLabel(fund.state) }}</t-tag>
        </div>
        <dl class="mobile-fund-metrics four-columns">
          <div><dt>评分</dt><dd class="score-value">{{ fund.researchScore?.toFixed(1) ?? '—' }}</dd></div>
          <div><dt>安全M1</dt><dd class="score-value">{{ formatPercent(fund.safeM1Probability) }}</dd></div>
          <div><dt>模型状态</dt><dd>{{ fund.modelState ? stateLabel(fund.modelState) : '—' }}</dd></div>
          <div><dt>风险概率</dt><dd class="metric-negative">{{ formatPercent(fund.drawdown12Probability) }}</dd></div>
        </dl>
        <p>{{ fund.stateReason }}</p>
      </router-link>
    </div>

    <t-empty v-else title="没有符合筛选条件的候选" description="可以清空搜索词或切换状态后重新查看。" class="candidate-filter-empty">
      <template #action><t-button variant="outline" @click="resetFilters">重置筛选</t-button></template>
    </t-empty>
  </t-card>

  <t-alert theme="info" title="候选池不是买入建议" message="候选状态只反映绝对收益趋势与回撤结构；正式研究仍需结合规模、经理变化、持仓集中度和组合暴露。" class="candidate-note" />
</template>
