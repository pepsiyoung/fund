<script setup lang="ts">
import { computed, onMounted, ref } from 'vue'
import { MessagePlugin, type PrimaryTableCol } from 'tdesign-vue-next'

import { fetchCandidates, fetchDashboard } from '@/api/research'
import type { DashboardSummary, FundCandidate, TrendState } from '@/types/research'
import { formatDate, formatPercent, stateLabel, stateTheme } from '@/utils/format'

const loading = ref(true)
const refreshing = ref(false)
const dashboard = ref<DashboardSummary | null>(null)
const candidates = ref<FundCandidate[]>([])
const activeMenu = ref('dashboard')
const loadError = ref<string | null>(null)

const stateDescriptions: Array<{ state: TrendState; description: string }> = [
  { state: 'PREPARING', description: '趋势改善，接近高位区' },
  { state: 'CONFIRMED', description: '绝对收益与突破同步确认' },
  { state: 'HOLDING', description: '趋势延续，回撤仍受控' },
  { state: 'COOLING', description: '停止新增，等待恢复' },
  { state: 'EXITED', description: '趋势结构已经破坏' },
]

const summaryCards = computed(() => [
  {
    label: '准入基金',
    value: dashboard.value?.eligibleCount ?? 0,
    suffix: '只',
    detail: `基金主体 ${dashboard.value?.universeCount ?? 0} 只`,
    tone: 'blue',
  },
  {
    label: '确认中',
    value: dashboard.value?.stateCounts.CONFIRMED ?? 0,
    suffix: '只',
    detail: '满足突破与绝对收益条件',
    tone: 'cyan',
  },
  {
    label: '持有中',
    value: dashboard.value?.stateCounts.HOLDING ?? 0,
    suffix: '只',
    detail: '趋势延续且回撤受控',
    tone: 'green',
  },
  {
    label: '降温中',
    value: dashboard.value?.stateCounts.COOLING ?? 0,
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

const datasetReady = computed(() => dashboard.value?.dataset.status === 'READY')
const dataThrough = computed(() => formatDate(dashboard.value?.dataset.dataThrough))

async function loadResearchData(showSuccess = false) {
  try {
    loadError.value = null
    const [summary, rows] = await Promise.all([fetchDashboard(), fetchCandidates()])
    dashboard.value = summary
    candidates.value = rows
    if (showSuccess) {
      MessagePlugin.success('研究数据已刷新')
    }
  } catch (error) {
    const message = error instanceof Error ? error.message : '研究服务暂不可用'
    loadError.value = message
    MessagePlugin.error(message)
  }
}

async function refresh() {
  refreshing.value = true
  await loadResearchData(true)
  refreshing.value = false
}

onMounted(async () => {
  await loadResearchData()
  loading.value = false
})
</script>

<template>
  <t-layout class="app-shell">
    <t-aside class="app-aside" width="248px">
      <div class="brand">
        <div class="brand-mark">F</div>
        <div>
          <strong>Fund Wave</strong>
          <span>场外公募研究</span>
        </div>
      </div>

      <t-menu v-model="activeMenu" theme="dark" class="main-menu">
        <t-menu-item value="dashboard">研究首页</t-menu-item>
        <t-menu-item value="candidates">主升候选池</t-menu-item>
        <t-menu-item value="funds">基金研究</t-menu-item>
        <t-menu-item value="episodes">历史案例库</t-menu-item>
        <t-menu-item value="backtest">回测中心</t-menu-item>
        <t-menu-item value="watchlist">自选观察</t-menu-item>
      </t-menu>

      <div class="aside-status">
        <span class="eyebrow">研究规则</span>
        <strong>V0 · 周频状态机</strong>
        <p>M1 20% · M2 35% · M3 50%</p>
        <t-tag theme="warning" variant="light-outline" size="small">内部研究</t-tag>
      </div>
    </t-aside>

    <t-layout>
      <t-header class="app-header">
        <div>
          <p class="eyebrow">ABSOLUTE RETURN RESEARCH</p>
          <h1>基金主升趋势研究</h1>
        </div>
        <div class="header-actions">
          <div class="data-date">
            <span>数据截止</span>
            <strong>{{ dataThrough }}</strong>
          </div>
          <t-button theme="primary" :loading="refreshing" @click="refresh">刷新数据</t-button>
        </div>
      </t-header>

      <t-content class="app-content">
        <t-skeleton v-if="loading" :row-col="[1, 1, 1, 1, 1]" animation="gradient" />

        <template v-else>
          <t-alert
            v-if="loadError || !datasetReady"
            theme="warning"
            :title="loadError ? '研究服务未连接' : '研究数据尚未导入'"
            :message="loadError || dashboard?.dataset.message || '等待基金主数据与复权净值。'"
            :close-btn="true"
            class="dataset-alert"
          />

          <section class="hero-panel">
            <div class="hero-copy">
              <span class="hero-kicker">本周研究概览</span>
              <h2>识别绝对收益趋势，<br />用回撤验证趋势质量。</h2>
              <p>
                系统每日同步净值，以周频状态机识别蓄势、确认、持有、降温与退出；所有结论均绑定数据版本和规则版本。
              </p>
            </div>
            <div class="hero-rule-grid">
              <div>
                <span>M1</span>
                <strong>26周 +20%</strong>
                <small>中级趋势</small>
              </div>
              <div>
                <span>M2</span>
                <strong>52周 +35%</strong>
                <small>标准主升浪</small>
              </div>
              <div>
                <span>M3</span>
                <strong>78周 +50%</strong>
                <small>大级别主升浪</small>
              </div>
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
              <div class="summary-value">
                <strong>{{ card.value }}</strong>
                <small>{{ card.suffix }}</small>
              </div>
              <p>{{ card.detail }}</p>
            </t-card>
          </section>

          <section class="content-grid">
            <t-card class="candidate-card" :bordered="false">
              <template #header>
                <div class="section-heading">
                  <div>
                    <span class="eyebrow">WEEKLY CANDIDATES</span>
                    <h3>主升趋势候选</h3>
                  </div>
                  <t-tag theme="primary" variant="light">{{ candidates.length }} 只</t-tag>
                </div>
              </template>

              <t-table
                v-if="candidates.length"
                row-key="fundCode"
                :data="candidates"
                :columns="columns"
                :hover="true"
                :stripe="false"
                table-layout="auto"
              >
                <template #fund="{ row }">
                  <div class="fund-cell">
                    <strong>{{ row.name }}</strong>
                    <span>{{ row.fundCode }} · {{ row.category }}</span>
                  </div>
                </template>
                <template #state="{ row }">
                  <t-tag :theme="stateTheme(row.state)" variant="light">
                    {{ stateLabel(row.state) }}
                  </t-tag>
                </template>
                <template #return13w="{ row }">
                  <span class="metric-positive">{{ formatPercent(row.return13w) }}</span>
                </template>
                <template #return26w="{ row }">
                  <span class="metric-positive">{{ formatPercent(row.return26w) }}</span>
                </template>
                <template #currentDrawdown="{ row }">
                  <span class="metric-negative">{{ formatPercent(row.currentDrawdown) }}</span>
                </template>
                <template #distance52wHigh="{ row }">
                  {{ formatPercent(row.distance52wHigh) }}
                </template>
              </t-table>

              <t-empty
                v-else
                title="暂无候选数据"
                description="完成基金主数据与复权净值导入后，候选会在这里生成。"
                class="empty-state"
              />
            </t-card>

            <aside class="side-column">
              <t-card class="method-card" title="状态机说明" :bordered="false">
                <div class="state-list">
                  <div v-for="item in stateDescriptions" :key="item.state">
                    <t-tag :theme="stateTheme(item.state)" variant="light" size="small">
                      {{ stateLabel(item.state) }}
                    </t-tag>
                    <span>{{ item.description }}</span>
                  </div>
                </div>
              </t-card>

              <t-card class="quality-card" title="数据质量" :bordered="false">
                <div class="quality-row">
                  <span>数据状态</span>
                  <t-tag :theme="datasetReady ? 'success' : 'warning'" variant="light">
                    {{ dashboard?.dataset.status || 'UNKNOWN' }}
                  </t-tag>
                </div>
                <div class="quality-row">
                  <span>数据版本</span>
                  <strong>{{ dashboard?.dataset.dataVersion || '—' }}</strong>
                </div>
                <div class="quality-row">
                  <span>活跃候选</span>
                  <strong>{{ dashboard?.activeCandidateCount ?? 0 }}</strong>
                </div>
                <p>正式信号只使用已经公布的净值和当时可见信息。</p>
              </t-card>
            </aside>
          </section>
        </template>
      </t-content>
    </t-layout>
  </t-layout>
</template>
