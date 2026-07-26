<script setup lang="ts">
defineOptions({ inheritAttrs: false })

import { computed, onMounted, onUnmounted, ref } from 'vue'
import { MessagePlugin } from 'tdesign-vue-next'

import {
  fetchDataAcquisitionRuns,
  fetchDataAcquisitionSummary,
  fetchModelSummary,
  fetchModelTrainingRuns,
  pauseDataAcquisition,
  resumeDataAcquisition,
  startDataAcquisition,
  startModelTraining,
} from '@/api/research'
import type { DataAcquisitionRun, DataAcquisitionSummary, ModelSummary, ModelTrainingRun } from '@/types/research'
import { formatDate, formatPercent } from '@/utils/format'

type ModelStatus = NonNullable<ModelSummary['latestModel']>['status']

const summary = ref<ModelSummary | null>(null)
const runs = ref<ModelTrainingRun[]>([])
const dataSummary = ref<DataAcquisitionSummary | null>(null)
const acquisitionRuns = ref<DataAcquisitionRun[]>([])
const loading = ref(true)
const starting = ref(false)
const controllingData = ref(false)
const error = ref<string | null>(null)
const minimumPositiveSamples = ref(200)
const acquisitionErrorRun = ref<DataAcquisitionRun | null>(null)
const acquisitionErrorVisible = ref(false)
let pollTimer: ReturnType<typeof setInterval> | undefined

const hasActiveRun = computed(
  () => (summary.value?.activeTrainingRuns ?? 0) > 0 || runs.value.some((run) => ['QUEUED', 'RUNNING'].includes(run.status)),
)
const latestMetrics = computed(() => summary.value?.latestModel?.metrics)
const activeAcquisition = computed(() => dataSummary.value?.activeRun ?? null)
const acquisitionProgress = computed(() => {
  const run = activeAcquisition.value
  if (!run?.totalFunds) return 0
  return Math.min(100, Math.round((run.processedFunds / run.totalFunds) * 100))
})
const positiveReadiness = computed(() => {
  const required = Math.max(minimumPositiveSamples.value, 1)
  return Math.min(100, Math.round(((summary.value?.positiveSampleCount ?? 0) / required) * 100))
})

async function loadModelData(silent = false) {
  try {
    const [nextSummary, nextRuns, nextDataSummary, nextAcquisitionRuns] = await Promise.all([
      fetchModelSummary(),
      fetchModelTrainingRuns(),
      fetchDataAcquisitionSummary(),
      fetchDataAcquisitionRuns(),
    ])
    summary.value = nextSummary
    runs.value = nextRuns
    dataSummary.value = nextDataSummary
    acquisitionRuns.value = nextAcquisitionRuns
    error.value = null
  } catch (caught) {
    error.value = caught instanceof Error ? caught.message : '模型服务暂不可用'
    if (!silent) MessagePlugin.error(error.value)
  } finally {
    loading.value = false
  }
}

async function controlAcquisition(action: 'start' | 'pause' | 'resume') {
  controllingData.value = true
  try {
    const active = activeAcquisition.value
    if (action === 'start') await startDataAcquisition()
    if (action === 'pause' && active) await pauseDataAcquisition(active.id)
    if (action === 'resume' && active) await resumeDataAcquisition(active.id)
    MessagePlugin.success({ start: '历史数据采集已进入队列', pause: '已请求安全暂停', resume: '采集任务已继续' }[action])
    await loadModelData(true)
  } catch (caught) {
    MessagePlugin.error(caught instanceof Error ? caught.message : '无法控制数据采集任务')
  } finally {
    controllingData.value = false
  }
}

async function startTraining() {
  starting.value = true
  try {
    const run = await startModelTraining(minimumPositiveSamples.value)
    MessagePlugin.success(run.status === 'RUNNING' ? '训练任务正在运行' : '训练任务已进入队列')
    await loadModelData(true)
  } catch (caught) {
    MessagePlugin.error(caught instanceof Error ? caught.message : '无法创建训练任务')
  } finally {
    starting.value = false
  }
}

function statusLabel(status: ModelTrainingRun['status']) {
  return { QUEUED: '排队中', RUNNING: '训练中', SUCCESS: '成功', FAILED: '失败' }[status]
}

function statusTheme(status: ModelTrainingRun['status']) {
  return { QUEUED: 'warning', RUNNING: 'primary', SUCCESS: 'success', FAILED: 'danger' }[status] as
    | 'warning'
    | 'primary'
    | 'success'
    | 'danger'
}

function acquisitionStatusLabel(status: DataAcquisitionRun['status']) {
  return {
    QUEUED: '排队中', RUNNING: '采集中', PAUSE_REQUESTED: '正在暂停',
    PAUSED: '已暂停', SUCCESS: '完成', FAILED: '失败',
  }[status]
}

function acquisitionTheme(status: DataAcquisitionRun['status']) {
  return {
    QUEUED: 'warning', RUNNING: 'primary', PAUSE_REQUESTED: 'warning',
    PAUSED: 'default', SUCCESS: 'success', FAILED: 'danger',
  }[status] as 'warning' | 'primary' | 'default' | 'success' | 'danger'
}

function phaseLabel(phase: string) {
  return {
    QUEUED: '等待执行', DISCOVERING: '刷新基金名录', FETCHING: '获取净值与元数据',
    PAUSED: '已安全暂停', BUILDING_DATASET: '生成基金—周样本', FINALIZING: '完成采集统计', COMPLETE: '处理完成',
    FAILED: '执行失败', VALIDATING_DATA: '检查样本', TRAINING: '模型训练与校准',
  }[phase] || phase
}

function formatCount(value: number | null | undefined) {
  return (value ?? 0).toLocaleString('zh-CN')
}

function acquisitionSourceLabel(source: DataAcquisitionRun['requestSource']) {
  return source === 'SCHEDULED' ? '自动获取' : '手动获取'
}

function showAcquisitionError(run: DataAcquisitionRun) {
  acquisitionErrorRun.value = run
  acquisitionErrorVisible.value = true
}

function clearAcquisitionError() {
  acquisitionErrorVisible.value = false
  acquisitionErrorRun.value = null
}

async function copyAcquisitionError() {
  const message = acquisitionErrorRun.value?.errorMessage
  if (!message) return

  try {
    await navigator.clipboard.writeText(message)
    MessagePlugin.success('错误信息已复制')
  } catch {
    MessagePlugin.error('复制失败，请手动选择错误信息')
  }
}

function formatExecutionTime(run: DataAcquisitionRun) {
  const value = run.startedAt ?? run.requestedAt
  if (!value) return '等待执行'
  const date = new Date(value)
  if (Number.isNaN(date.getTime())) return value
  return new Intl.DateTimeFormat('zh-CN', {
    timeZone: 'Asia/Shanghai',
    year: 'numeric',
    month: '2-digit',
    day: '2-digit',
    hour: '2-digit',
    minute: '2-digit',
    second: '2-digit',
    hour12: false,
  }).format(date)
}

function formatAcquisitionDuration(run: DataAcquisitionRun) {
  if (!run.startedAt) return '等待执行'
  const started = new Date(run.startedAt).getTime()
  const ended = new Date(run.finishedAt ?? run.updatedAt).getTime()
  if (!Number.isFinite(started) || !Number.isFinite(ended) || ended < started) return '—'

  const totalSeconds = Math.floor((ended - started) / 1000)
  const hours = Math.floor(totalSeconds / 3600)
  const minutes = Math.floor((totalSeconds % 3600) / 60)
  const seconds = totalSeconds % 60
  if (hours) return `${hours}小时${minutes}分${seconds}秒`
  if (minutes) return `${minutes}分${seconds}秒`
  return `${seconds}秒`
}

function formatProbability(value: number | null | undefined) {
  if (value == null || Number.isNaN(value)) return '—'
  return `${(value * 100).toFixed(1)}%`
}

function modelStatusLabel(status: ModelStatus) {
  return { SHADOW: '影子模型', APPROVED: '已批准', REJECTED: '已拒绝', ARCHIVED: '已归档' }[status] || status
}

onMounted(async () => {
  await loadModelData()
  pollTimer = setInterval(() => {
    void loadModelData(true)
  }, 5000)
})

onUnmounted(() => {
  if (pollTimer) clearInterval(pollTimer)
})
</script>

<template>
  <section class="page-intro model-intro">
    <div>
      <span class="eyebrow">PROBABILISTIC MODEL OPERATIONS</span>
      <h2>模型中心</h2>
      <p>查看点时样本、训练记录和不可变留出集结果；模型训练完成后仍需通过晋级门槛。</p>
    </div>
    <t-tag :theme="hasActiveRun ? 'primary' : 'default'" variant="light">
      {{ hasActiveRun ? '训练任务进行中' : '当前无训练任务' }}
    </t-tag>
  </section>

  <t-alert v-if="error" theme="danger" title="模型数据加载失败" :message="error" class="model-alert" />
  <t-skeleton v-if="loading" :row-col="[1, 1, 1, 1]" animation="gradient" />

  <template v-else>
    <t-card class="data-operations-card" :bordered="false">
      <template #header>
        <div class="section-heading">
          <div><span class="eyebrow">HISTORICAL SAMPLE ACQUISITION</span><h3>历史样本采集</h3></div>
          <t-tag variant="light">定时：{{ dataSummary?.schedule }}</t-tag>
        </div>
      </template>
      <div class="data-stat-grid">
        <div><span>基金数量</span><strong>{{ formatCount(dataSummary?.fundCount) }}</strong></div>
        <div><span>日净值记录</span><strong>{{ formatCount(dataSummary?.navRowCount) }}</strong></div>
        <div><span>元数据快照</span><strong>{{ formatCount(dataSummary?.metadataSnapshotCount) }}</strong></div>
        <div><span>源数据修订</span><strong>{{ formatCount(dataSummary?.revisionCount) }}</strong></div>
        <div><span>历史覆盖</span><strong class="coverage-value">{{ formatDate(dataSummary?.earliestNavDate) }} — {{ formatDate(dataSummary?.latestNavDate) }}</strong></div>
        <div><span>最近核验</span><strong class="coverage-value">{{ formatDate(dataSummary?.lastCheckedAt) }}</strong></div>
      </div>

      <div v-if="activeAcquisition" class="active-acquisition">
        <div class="acquisition-head">
          <div>
            <strong>采集 #{{ activeAcquisition.id }} · {{ phaseLabel(activeAcquisition.phase) }}</strong>
            <span v-if="activeAcquisition.currentFundCode">当前 {{ activeAcquisition.currentFundCode }} {{ activeAcquisition.currentFundName }}</span>
          </div>
          <t-tag :theme="acquisitionTheme(activeAcquisition.status)" variant="light">{{ acquisitionStatusLabel(activeAcquisition.status) }}</t-tag>
        </div>
        <t-progress :percentage="acquisitionProgress" :label="`${activeAcquisition.processedFunds} / ${activeAcquisition.totalFunds || '待发现'}`" />
        <div class="acquisition-metrics">
          <span>成功 {{ formatCount(activeAcquisition.successFunds) }}</span>
          <span>失败 {{ formatCount(activeAcquisition.failedFunds) }}</span>
          <span>新增 {{ formatCount(activeAcquisition.rowsInserted) }}</span>
          <span>修订 {{ formatCount(activeAcquisition.rowsUpdated) }}</span>
          <span>重复跳过 {{ formatCount(activeAcquisition.rowsUnchanged) }}</span>
          <span>更新时间 {{ formatDate(activeAcquisition.updatedAt) }}</span>
        </div>
      </div>
      <div class="acquisition-actions">
        <t-button v-if="!activeAcquisition" theme="primary" :loading="controllingData" @click="controlAcquisition('start')">开始全量获取</t-button>
        <t-button v-else-if="['RUNNING', 'QUEUED'].includes(activeAcquisition.status)" theme="warning" :loading="controllingData" @click="controlAcquisition('pause')">暂停获取</t-button>
        <t-button v-else-if="activeAcquisition.status === 'PAUSED'" theme="primary" :loading="controllingData" @click="controlAcquisition('resume')">继续获取</t-button>
        <span>相同基金与日期只保留一条；完全相同的数据跳过，净值变化写入修订审计。</span>
      </div>
    </t-card>

    <section class="model-stat-grid">
      <t-card :bordered="false"><span>特征样本</span><strong>{{ formatCount(summary?.featureSampleCount) }}</strong><p>全部基金—周特征</p></t-card>
      <t-card :bordered="false"><span>审计通过</span><strong>{{ formatCount(summary?.auditedSampleCount) }}</strong><p>可进入模型的数据</p></t-card>
      <t-card :bordered="false"><span>成熟样本</span><strong>{{ formatCount(summary?.matureSampleCount) }}</strong><p>具有完整26周观察期</p></t-card>
      <t-card :bordered="false"><span>安全M1正样本</span><strong>{{ formatCount(summary?.positiveSampleCount) }}</strong><p>默认最低要求200</p></t-card>
      <t-card :bordered="false"><span>训练次数</span><strong>{{ formatCount(summary?.totalTrainingRuns) }}</strong><p>成功 {{ formatCount(summary?.successfulTrainingRuns) }} 次</p></t-card>
    </section>

    <section class="model-main-grid">
      <t-card class="model-training-card" :bordered="false">
        <template #header><div><span class="eyebrow">MANUAL TRAINING</span><h3>手动开始训练</h3></div></template>
        <p>任务会先刷新点时数据集，再训练收益、回撤、M2/M3模型。HTTP请求不会等待训练完成。</p>
        <label>最低成熟正样本数</label>
        <t-input-number v-model="minimumPositiveSamples" :min="20" :max="10000" :step="20" />
        <t-progress :percentage="positiveReadiness" :label="`${summary?.positiveSampleCount ?? 0} / ${minimumPositiveSamples}`" />
        <t-button theme="primary" :loading="starting" :disabled="hasActiveRun || !!activeAcquisition" @click="startTraining">
          {{ activeAcquisition ? '等待数据采集完成' : hasActiveRun ? '已有任务进行中' : '开始训练' }}
        </t-button>
        <small>低于200个成熟正样本可以研究性训练，但永远不会获得自动晋级资格。</small>
      </t-card>

      <t-card class="model-result-card" :bordered="false">
        <template #header><div><span class="eyebrow">LATEST HOLDOUT RESULT</span><h3>最新模型结果</h3></div></template>
        <div v-if="summary?.latestModel" class="latest-model">
          <div class="latest-model-head">
            <div><strong>{{ summary.latestModel.modelVersion }}</strong><span>训练截止 {{ formatDate(summary.latestModel.trainedThrough) }}</span></div>
            <t-tag :theme="summary.latestModel.promotionEligible ? 'success' : 'warning'" variant="light">
              {{ summary.latestModel.promotionEligible ? '达到晋级门槛' : modelStatusLabel(summary.latestModel.status) }}
            </t-tag>
          </div>
          <dl class="model-metrics">
            <div><dt>安全M1命中率</dt><dd>{{ formatProbability(latestMetrics?.safe_m1_precision) }}</dd></div>
            <div><dt>召回率</dt><dd>{{ formatProbability(latestMetrics?.safe_m1_recall) }}</dd></div>
            <div><dt>相对规则提升</dt><dd>{{ formatPercent(latestMetrics?.precision_relative_improvement) }}</dd></div>
            <div><dt>Brier改善</dt><dd>{{ formatPercent(latestMetrics?.brier_relative_improvement) }}</dd></div>
            <div><dt>95%置信下界</dt><dd>{{ formatPercent(latestMetrics?.bootstrap_precision_delta_low_95) }}</dd></div>
            <div><dt>留出集样本</dt><dd>{{ latestMetrics?.sample_count ?? '—' }}</dd></div>
          </dl>
        </div>
        <t-empty v-else title="尚无模型结果" description="积累足够成熟样本后可从左侧发起首次训练。" />
      </t-card>
    </section>

    <t-card class="model-history-card" :bordered="false">
      <template #header><div><span class="eyebrow">TRAINING HISTORY</span><h3>训练记录</h3></div></template>
      <div v-if="runs.length" class="model-run-list">
        <article v-for="run in runs" :key="run.id" class="model-run-row">
          <div><strong>训练 #{{ run.id }}</strong><span>{{ formatDate(run.requestedAt) }}</span></div>
          <t-tag :theme="statusTheme(run.status)" variant="light">{{ statusLabel(run.status) }}</t-tag>
          <div><span>样本</span><strong>{{ run.sampleCount ?? '—' }}</strong></div>
          <div><span>正样本</span><strong>{{ run.positiveSampleCount ?? '—' }}</strong></div>
          <div class="run-model"><span>模型版本</span><strong>{{ run.modelVersion ?? '等待生成' }}</strong></div>
          <div v-if="run.status === 'RUNNING'" class="training-progress">
            <span>{{ run.currentStep || phaseLabel(run.phase) }}</span>
            <t-progress :percentage="run.progressPercent" />
          </div>
          <p v-if="run.errorMessage">{{ run.errorMessage }}</p>
        </article>
      </div>
      <t-empty v-else title="暂无训练记录" description="点击开始训练后，任务状态会显示在这里。" />
    </t-card>

    <t-card class="model-history-card" :bordered="false">
      <template #header><div><span class="eyebrow">ACQUISITION HISTORY</span><h3>数据获取记录</h3></div></template>
      <div v-if="acquisitionRuns.length" class="acquisition-history">
        <article v-for="run in acquisitionRuns" :key="run.id">
          <div><span>获取批次</span><strong>#{{ run.id }}</strong></div>
          <div><span>获取类别</span><strong>{{ acquisitionSourceLabel(run.requestSource) }}</strong></div>
          <div class="acquisition-fund-count"><span>基金数</span><strong>{{ formatCount(run.processedFunds) }} 只</strong></div>
          <div class="acquisition-row-count"><span>获取数据量</span><strong>{{ formatCount(run.rowsReceived) }} 条</strong></div>
          <div><span>执行时间</span><strong>{{ formatExecutionTime(run) }}</strong></div>
          <div><span>获取耗时</span><strong>{{ formatAcquisitionDuration(run) }}</strong></div>
          <div class="acquisition-status-actions">
            <t-tag :theme="acquisitionTheme(run.status)" variant="light">{{ acquisitionStatusLabel(run.status) }}</t-tag>
            <t-button
              v-if="run.errorMessage"
              class="error-detail-trigger"
              theme="danger"
              variant="text"
              size="small"
              @click="showAcquisitionError(run)"
            >
              查看错误
            </t-button>
          </div>
        </article>
      </div>
      <t-empty v-else title="暂无采集记录" description="开始全量获取后，处理进度会显示在这里。" />
    </t-card>

    <t-dialog
      v-model:visible="acquisitionErrorVisible"
      :header="`数据获取 #${acquisitionErrorRun?.id ?? ''} 错误详情`"
      :footer="false"
      width="min(720px, 92vw)"
      @close="clearAcquisitionError"
    >
      <div v-if="acquisitionErrorRun" class="acquisition-error-detail">
        <div class="error-detail-summary">
          <span>{{ acquisitionSourceLabel(acquisitionErrorRun.requestSource) }}</span>
          <span>{{ formatExecutionTime(acquisitionErrorRun) }}</span>
          <span>已处理 {{ formatCount(acquisitionErrorRun.processedFunds) }}/{{ formatCount(acquisitionErrorRun.totalFunds) }} 只基金</span>
        </div>
        <div class="error-detail-content">
          <t-tooltip content="复制错误信息" placement="left">
            <t-button
              class="copy-error-button"
              data-testid="copy-acquisition-error"
              aria-label="复制错误信息"
              shape="square"
              theme="default"
              variant="text"
              @click="copyAcquisitionError"
            >
              <t-icon name="file-copy" />
            </t-button>
          </t-tooltip>
          <pre>{{ acquisitionErrorRun.errorMessage }}</pre>
        </div>
      </div>
    </t-dialog>
  </template>
</template>

<style scoped>
.model-intro, .latest-model-head, .model-run-row { display: flex; align-items: center; justify-content: space-between; gap: 18px; }
.data-operations-card { margin-bottom: 16px; }
.section-heading, .acquisition-head { display: flex; align-items: center; justify-content: space-between; gap: 16px; }
.data-stat-grid { display: grid; grid-template-columns: repeat(6, minmax(0, 1fr)); gap: 12px; }
.data-stat-grid > div { padding: 14px; border-radius: 8px; background: var(--td-bg-color-secondarycontainer); }
.data-stat-grid span, .active-acquisition span, .acquisition-actions span, .acquisition-history span { color: var(--td-text-color-secondary); font-size: 12px; }
.data-stat-grid strong { display: block; margin-top: 7px; font-size: 22px; }
.data-stat-grid .coverage-value { font-size: 14px; line-height: 1.5; }
.active-acquisition { margin-top: 18px; padding: 16px; border: 1px solid var(--td-component-stroke); border-radius: 10px; }
.acquisition-head strong, .acquisition-head span { display: block; }
.acquisition-head span { margin-top: 5px; }
.active-acquisition .t-progress { margin-top: 15px; }
.acquisition-metrics, .acquisition-actions { display: flex; align-items: center; flex-wrap: wrap; gap: 14px; margin-top: 14px; }
.acquisition-history article { display: grid; grid-template-columns: 80px 100px 100px 150px minmax(210px, 1fr) 150px 80px; align-items: center; gap: 14px; padding: 14px 0; border-bottom: 1px solid var(--td-component-stroke); }
.acquisition-history article > div span { display: block; margin-bottom: 5px; }
.acquisition-history article > div strong { display: block; }
.acquisition-history article > div small { display: block; margin-top: 4px; color: var(--td-text-color-placeholder); }
.acquisition-status-actions { display: flex; align-items: center; flex-wrap: wrap; gap: 4px; }
.error-detail-trigger { padding-right: 0; padding-left: 0; }
.acquisition-error-detail { min-width: 0; }
.error-detail-summary { display: flex; flex-wrap: wrap; gap: 8px 16px; margin-bottom: 14px; color: var(--td-text-color-secondary); font-size: 13px; }
.error-detail-content { position: relative; }
.copy-error-button { position: absolute; z-index: 1; top: 8px; right: 8px; background: var(--td-bg-color-container); box-shadow: 0 1px 4px rgba(0, 0, 0, .12); }
.acquisition-error-detail pre { max-height: 52vh; margin: 0; padding: 14px 52px 14px 14px; overflow: auto; border-radius: 8px; background: var(--td-bg-color-secondarycontainer); color: var(--td-text-color-primary); font-family: ui-monospace, SFMono-Regular, Menlo, Monaco, Consolas, monospace; font-size: 12px; line-height: 1.65; white-space: pre-wrap; overflow-wrap: anywhere; }
.training-progress { grid-column: 1 / -1; width: 100%; }
.model-stat-grid { display: grid; grid-template-columns: repeat(5, minmax(0, 1fr)); gap: 14px; margin-bottom: 16px; }
.model-stat-grid span, .model-run-row span, .latest-model span { color: var(--td-text-color-secondary); font-size: 12px; }
.model-stat-grid strong { display: block; margin: 8px 0 3px; font-size: 28px; }
.model-stat-grid p, .model-training-card p { margin: 0; color: var(--td-text-color-secondary); }
.model-main-grid { display: grid; grid-template-columns: minmax(320px, .8fr) minmax(480px, 1.2fr); gap: 16px; }
.model-training-card label { display: block; margin: 22px 0 8px; font-weight: 600; }
.model-training-card .t-input-number, .model-training-card .t-progress { width: 100%; margin-bottom: 18px; }
.model-training-card small { display: block; margin-top: 14px; color: var(--td-text-color-secondary); line-height: 1.6; }
.latest-model-head strong { display: block; margin-bottom: 5px; }
.model-metrics { display: grid; grid-template-columns: repeat(3, 1fr); gap: 12px; margin: 22px 0 0; }
.model-metrics div { padding: 14px; border-radius: 8px; background: var(--td-bg-color-secondarycontainer); }
.model-metrics dt { color: var(--td-text-color-secondary); font-size: 12px; }
.model-metrics dd { margin: 7px 0 0; font-size: 20px; font-weight: 700; }
.model-history-card { margin-top: 16px; }
.model-run-row { display: grid; grid-template-columns: 140px 90px 90px 90px minmax(220px, 1fr); padding: 14px 0; border-bottom: 1px solid var(--td-component-stroke); }
.model-run-row > div strong { display: block; margin-top: 4px; }
.model-run-row p { grid-column: 1 / -1; margin: 8px 0 0; color: var(--td-error-color); }
.model-alert { margin-bottom: 16px; }
@media (max-width: 1100px) { .data-stat-grid { grid-template-columns: repeat(3, 1fr); } .acquisition-history article { grid-template-columns: repeat(4, 1fr); } .model-stat-grid { grid-template-columns: repeat(3, 1fr); } .model-main-grid { grid-template-columns: 1fr; } }
@media (max-width: 700px) { .model-intro, .section-heading, .acquisition-head { align-items: flex-start; flex-direction: column; } .data-stat-grid { grid-template-columns: repeat(2, 1fr); } .acquisition-history article { grid-template-columns: 1fr 1fr; } .model-stat-grid { grid-template-columns: repeat(2, 1fr); } .model-metrics { grid-template-columns: repeat(2, 1fr); } .model-run-row { grid-template-columns: 1fr 90px; } .model-run-row > div { grid-column: 1; } .model-run-row .t-tag { grid-column: 2; grid-row: 1; } }
</style>
