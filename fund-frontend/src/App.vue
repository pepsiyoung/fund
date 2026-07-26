<script setup lang="ts">
import { computed, onMounted, ref, watch } from 'vue'
import { MessagePlugin } from 'tdesign-vue-next'
import { useRoute, useRouter } from 'vue-router'

import {
  fetchCandidates,
  fetchDashboard,
  fetchRiskAlerts,
  fetchStateChanges,
  fetchUniverse,
} from '@/api/research'
import type {
  DashboardSummary,
  FundCandidate,
  FundRiskAlert,
  FundStateChange,
  FundUniverseItem,
} from '@/types/research'
import { formatDate } from '@/utils/format'

const route = useRoute()
const router = useRouter()
const loading = ref(true)
const refreshing = ref(false)
const dashboard = ref<DashboardSummary | null>(null)
const candidates = ref<FundCandidate[]>([])
const universe = ref<FundUniverseItem[]>([])
const stateChanges = ref<FundStateChange[]>([])
const riskAlerts = ref<FundRiskAlert[]>([])
const loadError = ref<string | null>(null)
const mobileMenuOpen = ref(false)

const activeMenu = ref('funds')
const pageTitle = computed(() => String(route.meta.title || '基金主升趋势研究'))
const datasetReady = computed(() => dashboard.value?.dataset.status === 'READY')
const dataThrough = computed(() => formatDate(dashboard.value?.dataset.dataThrough))

function navigateTo(name: string) {
  mobileMenuOpen.value = false
  if (name !== route.name) void router.push({ name })
}

watch(
  () => route.name,
  (routeName) => {
    if (routeName && routeName !== 'fund-detail') activeMenu.value = String(routeName)
    mobileMenuOpen.value = false
  },
  { immediate: true },
)

async function loadResearchData(showSuccess = false) {
  try {
    loadError.value = null
    const [summary, rows, universeRows, changeRows, alertRows] = await Promise.all([
      fetchDashboard(),
      fetchCandidates(),
      fetchUniverse(),
      fetchStateChanges(),
      fetchRiskAlerts(),
    ])
    dashboard.value = summary
    candidates.value = rows
    universe.value = universeRows
    stateChanges.value = changeRows
    riskAlerts.value = alertRows
    if (showSuccess) MessagePlugin.success('研究数据已刷新')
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

      <t-menu :value="activeMenu" theme="dark" class="main-menu">
        <t-menu-item value="dashboard" @click="navigateTo('dashboard')">研究首页</t-menu-item>
        <t-menu-item value="candidates" @click="navigateTo('candidates')">主升候选池</t-menu-item>
        <t-menu-item value="funds" @click="navigateTo('funds')">基金研究</t-menu-item>
        <t-menu-item value="episodes" @click="navigateTo('episodes')">历史案例库</t-menu-item>
        <t-menu-item value="backtest" @click="navigateTo('backtest')">回测中心</t-menu-item>
        <t-menu-item value="models" @click="navigateTo('models')">模型中心</t-menu-item>
        <t-menu-item value="watchlist" @click="navigateTo('watchlist')">自选观察</t-menu-item>
      </t-menu>

      <div class="aside-status">
        <span class="eyebrow">研究规则</span>
        <strong>规则基线 + 概率模型</strong>
        <p>M1 20% · M2 35% · M3 50%</p>
        <t-tag theme="warning" variant="light-outline" size="small">内部研究</t-tag>
      </div>
    </t-aside>

    <t-layout>
      <t-header class="app-header">
        <div class="mobile-brand" aria-label="Fund Wave">
          <div class="brand-mark">F</div>
          <strong>Fund Wave</strong>
        </div>
        <div class="header-title">
          <p class="eyebrow">ABSOLUTE RETURN RESEARCH</p>
          <h1>{{ pageTitle }}</h1>
        </div>
        <div class="header-actions">
          <div class="data-date">
            <span>数据截止</span>
            <strong>{{ dataThrough }}</strong>
          </div>
          <t-button theme="primary" :loading="refreshing" @click="refresh">刷新数据</t-button>
          <button
            class="mobile-menu-button"
            type="button"
            aria-label="打开全部菜单"
            :aria-expanded="mobileMenuOpen"
            @click="mobileMenuOpen = true"
          >
            <span></span><span></span><span></span>
          </button>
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
          <router-view v-slot="{ Component }">
            <component
              :is="Component"
              :dashboard="dashboard"
              :candidates="candidates"
              :universe="universe"
              :state-changes="stateChanges"
              :risk-alerts="riskAlerts"
            />
          </router-view>
        </template>
      </t-content>
    </t-layout>

    <nav class="mobile-bottom-nav" aria-label="手机端主导航">
      <button :class="{ active: activeMenu === 'dashboard' }" type="button" @click="navigateTo('dashboard')">
        <span class="mobile-nav-icon">⌂</span><span>首页</span>
      </button>
      <button :class="{ active: activeMenu === 'candidates' }" type="button" @click="navigateTo('candidates')">
        <span class="mobile-nav-icon">◇</span><span>候选</span>
      </button>
      <button :class="{ active: activeMenu === 'funds' }" type="button" @click="navigateTo('funds')">
        <span class="mobile-nav-icon">⌁</span><span>基金</span>
      </button>
      <button :class="{ active: activeMenu === 'watchlist' }" type="button" @click="navigateTo('watchlist')">
        <span class="mobile-nav-icon">☆</span><span>自选</span>
      </button>
    </nav>

    <transition name="mobile-menu-fade">
      <div v-if="mobileMenuOpen" class="mobile-menu-layer" @click.self="mobileMenuOpen = false">
        <aside class="mobile-menu-panel" aria-label="全部功能导航">
          <div class="mobile-menu-head">
            <div class="brand">
              <div class="brand-mark">F</div>
              <div><strong>Fund Wave</strong><span>场外公募研究</span></div>
            </div>
            <button type="button" aria-label="关闭菜单" @click="mobileMenuOpen = false">×</button>
          </div>
          <div class="mobile-menu-list">
            <button :class="{ active: activeMenu === 'dashboard' }" @click="navigateTo('dashboard')"><span>研究首页</span><small>研究数据总览</small></button>
            <button :class="{ active: activeMenu === 'candidates' }" @click="navigateTo('candidates')"><span>主升候选池</span><small>筛选趋势候选</small></button>
            <button :class="{ active: activeMenu === 'funds' }" @click="navigateTo('funds')"><span>基金研究</span><small>基金资料与趋势</small></button>
            <button :class="{ active: activeMenu === 'episodes' }" @click="navigateTo('episodes')"><span>历史案例库</span><small>回看状态变化</small></button>
            <button :class="{ active: activeMenu === 'backtest' }" @click="navigateTo('backtest')"><span>回测中心</span><small>验证研究规则</small></button>
            <button :class="{ active: activeMenu === 'models' }" @click="navigateTo('models')"><span>模型中心</span><small>训练与评估概率模型</small></button>
            <button :class="{ active: activeMenu === 'watchlist' }" @click="navigateTo('watchlist')"><span>自选观察</span><small>跟踪关注基金</small></button>
          </div>
        </aside>
      </div>
    </transition>
  </t-layout>
</template>
