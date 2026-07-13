<script setup lang="ts">
import { computed, ref, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'

import { fetchFundDetail } from '@/api/research'
import FundTrendCharts from '@/components/FundTrendCharts.vue'
import type {
  FundCandidate,
  FundDetail,
  FundRiskAlert,
  FundUniverseItem,
  TrendState,
} from '@/types/research'
import { formatDate, formatPercent, stateLabel, stateTheme } from '@/utils/format'

const props = defineProps<{
  candidates: FundCandidate[]
  universe: FundUniverseItem[]
  riskAlerts: FundRiskAlert[]
}>()

const route = useRoute()
const router = useRouter()
const detail = ref<FundDetail | null>(null)
const loading = ref(true)
const loadError = ref<string | null>(null)

const latest = computed(() => {
  const snapshots = detail.value?.snapshots
  return snapshots?.[snapshots.length - 1] ?? null
})
const universeItem = computed(() => props.universe.find((item) => item.fundCode === detail.value?.fundCode))
const candidate = computed(() => props.candidates.find((item) => item.fundCode === detail.value?.fundCode))
const riskAlert = computed(() => props.riskAlerts.find((item) => item.fundCode === detail.value?.fundCode))

const stateChanges = computed(() => {
  const rows = detail.value?.snapshots ?? []
  const changes: Array<{ date: string; from: TrendState; to: TrendState; reason: string }> = []
  for (let index = 1; index < rows.length; index += 1) {
    const previous = rows[index - 1]!
    const current = rows[index]!
    if (previous.state !== current.state) {
      changes.push({
        date: current.weekDate,
        from: previous.state,
        to: current.state,
        reason: current.stateReason,
      })
    }
  }
  return changes.reverse()
})

const metrics = computed(() => {
  const row = latest.value
  return [
    { label: '最新复权净值', value: row ? row.adjustedNav.toFixed(4) : '—', tone: 'primary' },
    { label: '13周收益', value: formatPercent(row?.return13w), tone: (row?.return13w ?? 0) >= 0 ? 'positive' : 'negative' },
    { label: '当前回撤', value: formatPercent(row?.currentDrawdown), tone: 'negative' },
    { label: '距52周高点', value: formatPercent(row?.distance52wHigh), tone: 'warning' },
  ]
})

function formatScale(value: number | null | undefined) {
  return value == null ? '—' : `${(value / 100_000_000).toFixed(2)} 亿`
}

function backToPrevious() {
  if (window.history.state?.back) router.back()
  else void router.push({ name: 'candidates' })
}

async function loadFund(fundCode: string) {
  loading.value = true
  loadError.value = null
  try {
    detail.value = await fetchFundDetail(fundCode)
  } catch (error) {
    detail.value = null
    loadError.value = error instanceof Error ? error.message : '基金详情加载失败'
  } finally {
    loading.value = false
  }
}

watch(
  () => String(route.params.fundCode || ''),
  (fundCode) => {
    if (fundCode) void loadFund(fundCode)
  },
  { immediate: true },
)
</script>

<template>
  <section class="fund-detail-page">
    <button class="detail-back" type="button" @click="backToPrevious">← 返回上一页</button>

    <t-skeleton v-if="loading" :row-col="[1, 1, 1, 1, 1, 1]" animation="gradient" class="detail-skeleton" />
    <t-alert v-else-if="loadError" theme="error" title="基金详情加载失败" :message="loadError">
      <template #operation><t-button variant="text" @click="loadFund(String(route.params.fundCode))">重试</t-button></template>
    </t-alert>

    <template v-else-if="detail">
      <header class="fund-detail-hero">
        <div class="detail-identity">
          <div class="detail-title-row">
            <div>
              <span class="eyebrow">FUND RESEARCH PROFILE</span>
              <h2>{{ detail.name }}</h2>
            </div>
            <t-tag v-if="latest" :theme="stateTheme(latest.state)" variant="light" size="large">
              {{ stateLabel(latest.state) }}
            </t-tag>
          </div>
          <div class="detail-meta-line">
            <span>{{ detail.fundCode }}</span>
            <span>{{ detail.category }}</span>
            <span>{{ detail.fundManager || '经理信息待补充' }}</span>
            <span>数据截至 {{ formatDate(latest?.weekDate) }}</span>
          </div>
        </div>
        <div class="detail-actions">
          <t-button variant="outline" disabled>加入自选</t-button>
          <t-button theme="primary" disabled>基金对比</t-button>
        </div>
      </header>

      <div class="detail-metric-grid">
        <t-card v-for="metric in metrics" :key="metric.label" :bordered="false" class="detail-metric-card">
          <span>{{ metric.label }}</span>
          <strong :class="`metric-${metric.tone}`">{{ metric.value }}</strong>
        </t-card>
      </div>

      <div class="detail-main-grid">
        <t-card :bordered="false" class="detail-chart-card">
          <FundTrendCharts :snapshots="detail.snapshots" />
        </t-card>

        <aside class="detail-insight-column">
          <t-card :bordered="false" class="detail-insight-card">
            <template #header><div><span class="eyebrow">CURRENT VIEW</span><h3>当前研究结论</h3></div></template>
            <div v-if="latest" class="current-state-block">
              <div class="current-state-title">
                <t-tag :theme="stateTheme(latest.state)" variant="light">{{ stateLabel(latest.state) }}</t-tag>
                <span>{{ candidate?.researchScore?.toFixed(1) ?? '—' }} 分</span>
              </div>
              <p>{{ latest.stateReason }}</p>
              <dl class="insight-metrics">
                <div><dt>4周收益</dt><dd>{{ formatPercent(latest.return4w) }}</dd></div>
                <div><dt>26周收益</dt><dd>{{ formatPercent(latest.return26w) }}</dd></div>
                <div><dt>52周收益</dt><dd>{{ formatPercent(latest.return52w) }}</dd></div>
              </dl>
            </div>
          </t-card>

          <t-card :bordered="false" class="detail-insight-card">
            <template #header><div><span class="eyebrow">DAILY RISK</span><h3>风险状态</h3></div></template>
            <div v-if="riskAlert" class="detail-risk-alert">
              <t-tag :theme="riskAlert.alertLevel === 'HIGH' ? 'danger' : 'warning'" variant="light">
                {{ riskAlert.alertLevel === 'HIGH' ? '高风险' : '关注' }}
              </t-tag>
              <p>{{ riskAlert.alertReason }}</p>
              <span>{{ formatDate(riskAlert.navDate) }} · 1日 {{ formatPercent(riskAlert.return1d) }}</span>
            </div>
            <div v-else class="detail-risk-clear">
              <span class="risk-clear-dot"></span>
              <div><strong>当前无日频预警</strong><p>未触发单日、5日跌幅或回撤阈值。</p></div>
            </div>
          </t-card>
        </aside>
      </div>

      <div class="detail-lower-grid">
        <t-card :bordered="false" class="detail-panel state-history-card">
          <template #header>
            <div class="section-heading"><div><span class="eyebrow">STATE TIMELINE</span><h3>状态变化时间线</h3></div><t-tag variant="light">{{ stateChanges.length }} 次</t-tag></div>
          </template>
          <div v-if="stateChanges.length" class="detail-timeline">
            <div v-for="change in stateChanges.slice(0, 10)" :key="`${change.date}-${change.to}`" class="timeline-row">
              <span class="timeline-date">{{ change.date }}</span>
              <div class="timeline-flow">
                <t-tag :theme="stateTheme(change.from)" variant="light" size="small">{{ stateLabel(change.from) }}</t-tag>
                <span>→</span>
                <t-tag :theme="stateTheme(change.to)" variant="light" size="small">{{ stateLabel(change.to) }}</t-tag>
              </div>
              <p>{{ change.reason }}</p>
            </div>
          </div>
          <t-empty v-else title="暂无状态切换" description="当前两年观察窗口内状态保持稳定。" />
        </t-card>

        <t-card :bordered="false" class="detail-panel fund-profile-card">
          <template #header><div><span class="eyebrow">FUND PROFILE</span><h3>基金资料</h3></div></template>
          <dl class="profile-list">
            <div><dt>基金代码</dt><dd>{{ detail.fundCode }}</dd></div>
            <div><dt>主份额代码</dt><dd>{{ detail.primaryShareCode || '—' }}</dd></div>
            <div><dt>成立日期</dt><dd>{{ formatDate(detail.inceptionDate) }}</dd></div>
            <div><dt>基金经理</dt><dd>{{ detail.fundManager || '—' }}</dd></div>
            <div><dt>基金公司</dt><dd>{{ universeItem?.fundCompany || '—' }}</dd></div>
            <div><dt>最新规模</dt><dd>{{ formatScale(universeItem?.latestScaleCny) }}</dd></div>
            <div><dt>申购状态</dt><dd>{{ universeItem?.subscriptionStatus || '—' }}</dd></div>
            <div><dt>准入结论</dt><dd>{{ universeItem?.eligible ? '已准入' : '未准入' }}</dd></div>
          </dl>
        </t-card>
      </div>

      <t-alert theme="info" title="研究结果说明" message="趋势状态和图表仅用于内部研究，不构成投资建议；所有指标均以当前数据版本重新计算。" class="detail-disclaimer" />
    </template>
  </section>
</template>
