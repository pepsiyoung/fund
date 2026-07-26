import { afterEach, describe, expect, it, vi } from 'vitest'
import { flushPromises, mount } from '@vue/test-utils'
import TDesign from 'tdesign-vue-next'

import ModelCenterView from '../views/ModelCenterView.vue'

const summary = {
  featureSampleCount: 1200,
  auditedSampleCount: 1000,
  matureSampleCount: 800,
  positiveSampleCount: 230,
  totalTrainingRuns: 3,
  successfulTrainingRuns: 2,
  activeTrainingRuns: 0,
  latestModel: {
    modelVersion: 'probabilistic-trend-v1.0-test',
    status: 'SHADOW',
    trainedThrough: '2026-06-30',
    promotionEligible: true,
    metrics: {
      sample_count: 160,
      safe_m1_precision: 0.68,
      safe_m1_recall: 0.51,
      precision_relative_improvement: 0.18,
      brier_relative_improvement: 0.07,
      bootstrap_precision_delta_low_95: 0.02,
    },
    createdAt: '2026-07-18T10:00:00Z',
  },
}

const dataSummary = {
  fundCount: 7558,
  navRowCount: 111939,
  metadataSnapshotCount: 76,
  revisionCount: 0,
  earliestNavDate: '2014-01-02',
  latestNavDate: '2026-07-17',
  lastCheckedAt: '2026-07-19T09:15:47Z',
  schedule: '每日 03:00',
  activeRun: null,
  latestRun: null,
}

const acquisitionRun = {
  id: 1,
  status: 'FAILED',
  phase: 'FAILED',
  requestSource: 'MANUAL',
  totalFunds: 7558,
  processedFunds: 7558,
  successFunds: 6942,
  failedFunds: 616,
  rowsReceived: 11582471,
  rowsInserted: 11542989,
  rowsUpdated: 0,
  rowsUnchanged: 39482,
  currentFundCode: null,
  currentFundName: null,
  earliestNavDate: '2001-09-21',
  latestNavDate: '2026-07-17',
  errorMessage: '测试采集错误详情：数据库参数类型不明确',
  requestedAt: '2026-07-19T09:13:57Z',
  startedAt: '2026-07-19T09:14:07Z',
  updatedAt: '2026-07-19T13:09:32Z',
  finishedAt: '2026-07-19T13:09:32Z',
}

const failedTrainingRun = {
  id: 4,
  status: 'FAILED',
  phase: 'FAILED',
  progressPercent: 5,
  currentStep: '训练进程中断',
  minimumPositiveSamples: 200,
  sampleCount: null,
  positiveSampleCount: null,
  modelVersion: null,
  metrics: {},
  errorMessage: '训练服务在任务执行期间重启，当前训练进程已中断；系统已自动将孤儿任务标记为失败，请重新发起训练。',
  requestedAt: '2026-07-19T13:48:16Z',
  startedAt: '2026-07-19T13:48:37Z',
  updatedAt: '2026-07-19T15:06:45Z',
  finishedAt: '2026-07-19T15:06:45Z',
}

describe('ModelCenterView', () => {
  afterEach(() => vi.restoreAllMocks())

  it('shows model statistics and submits a manual training request', async () => {
    const writeText = vi.fn().mockResolvedValue(undefined)
    Object.defineProperty(navigator, 'clipboard', {
      configurable: true,
      value: { writeText },
    })
    const fetchMock = vi.spyOn(globalThis, 'fetch').mockImplementation(async (input, init) => {
      const path = String(input)
      if (init?.method === 'POST') {
        return new Response(
          JSON.stringify({
            id: 4,
            status: 'QUEUED',
            minimumPositiveSamples: 200,
            sampleCount: null,
            positiveSampleCount: null,
            modelVersion: null,
            metrics: {},
            errorMessage: null,
            requestedAt: '2026-07-18T10:05:00Z',
            startedAt: null,
            finishedAt: null,
          }),
          { status: 202 },
        )
      }
      if (path.includes('/data-acquisition/summary')) {
        return new Response(JSON.stringify(dataSummary), { status: 200 })
      }
      if (path.includes('/data-acquisition/runs')) {
        return new Response(JSON.stringify([acquisitionRun]), { status: 200 })
      }
      if (path.includes('/models/summary')) {
        return new Response(JSON.stringify(summary), { status: 200 })
      }
      if (path.includes('/training-runs')) {
        return new Response(JSON.stringify([failedTrainingRun]), { status: 200 })
      }
      return new Response(JSON.stringify([]), { status: 200 })
    })
    const wrapper = mount(ModelCenterView, {
      attachTo: document.body,
      global: { plugins: [TDesign] },
    })
    await flushPromises()

    expect(wrapper.text()).toContain('模型中心')
    expect(wrapper.text()).toContain('1,200')
    expect(wrapper.text()).toContain('probabilistic-trend-v1.0-test')
    expect(wrapper.text()).toContain('111,939')
    expect(wrapper.text()).toContain('手动获取')
    expect(wrapper.text()).toContain('11,582,471 条')
    expect(wrapper.find('.acquisition-fund-count').text()).toBe('基金数7,558 只')
    expect(wrapper.find('.acquisition-row-count').text()).toBe('获取数据量11,582,471 条')
    expect(wrapper.text()).toContain('3小时55分25秒')
    expect(wrapper.text()).not.toContain('测试采集错误详情')
    const errorButton = wrapper.findAll('button').find((button) => button.text().includes('查看错误'))
    expect(errorButton).toBeDefined()
    await errorButton!.trigger('click')
    await flushPromises()
    expect(document.body.textContent).toContain('数据获取 #1 错误详情')
    expect(document.body.textContent).toContain('测试采集错误详情：数据库参数类型不明确')
    const copyErrorButton = document.querySelector<HTMLButtonElement>('[data-testid="copy-acquisition-error"]')
    expect(copyErrorButton).not.toBeNull()
    copyErrorButton!.click()
    await flushPromises()
    expect(writeText).toHaveBeenCalledWith('测试采集错误详情：数据库参数类型不明确')
    expect(wrapper.text()).toContain('训练进程已中断')
    expect(wrapper.text()).toContain('请重新发起训练')

    const startButton = wrapper.findAll('button').find((button) => button.text().includes('开始训练'))
    expect(startButton).toBeDefined()
    await startButton!.trigger('click')
    await flushPromises()

    const postCall = fetchMock.mock.calls.find(([, init]) => init?.method === 'POST')
    expect(postCall?.[0]).toBe('/api/v1/research/models/training-runs')
    expect(postCall?.[1]?.body).toBe(JSON.stringify({ minimumPositiveSamples: 200 }))
    wrapper.unmount()
  })
})
