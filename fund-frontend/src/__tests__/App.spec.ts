import { afterEach, describe, expect, it, vi } from 'vitest'
import { flushPromises, mount } from '@vue/test-utils'
import TDesign from 'tdesign-vue-next'
import { createMemoryHistory, createRouter } from 'vue-router'

import App from '../App.vue'
import { routes } from '../router'

const dashboard = {
  asOf: null,
  universeCount: 0,
  eligibleCount: 0,
  activeCandidateCount: 0,
  stateCounts: {
    OUTSIDE: 0,
    PREPARING: 0,
    CONFIRMED: 0,
    HOLDING: 0,
    COOLING: 0,
    EXITED: 0,
    EVENT_EXIT: 0,
  },
  dataset: {
    status: 'EMPTY',
    dataThrough: null,
    dataVersion: null,
    message: '等待导入数据',
    updatedAt: null,
  },
}

describe('App', () => {
  afterEach(() => vi.restoreAllMocks())

  it('renders the research dashboard and empty dataset state', async () => {
    vi.spyOn(globalThis, 'fetch')
      .mockResolvedValueOnce(new Response(JSON.stringify(dashboard), { status: 200 }))
      .mockResolvedValueOnce(new Response(JSON.stringify([]), { status: 200 }))
      .mockResolvedValueOnce(new Response(JSON.stringify([]), { status: 200 }))
      .mockResolvedValueOnce(new Response(JSON.stringify([]), { status: 200 }))
      .mockResolvedValueOnce(new Response(JSON.stringify([]), { status: 200 }))

    const router = createRouter({ history: createMemoryHistory(), routes })
    await router.push('/')
    await router.isReady()
    const wrapper = mount(App, { global: { plugins: [TDesign, router] } })
    await flushPromises()

    expect(wrapper.text()).toContain('基金主升趋势研究')
    expect(wrapper.text()).toContain('研究数据尚未导入')
    expect(wrapper.text()).toContain('暂无候选数据')
    expect(wrapper.find('.research-meta-bar').exists()).toBe(true)
    expect(wrapper.find('.side-column').exists()).toBe(false)
    expect(wrapper.find('.candidate-card-full').exists()).toBe(true)
    const tooltipContents = wrapper
      .findAllComponents({ name: 'TTooltip' })
      .map((tooltip) => String(tooltip.props('content') || ''))
    expect(tooltipContents).toContain(
      '绝对收益、均线结构和高位突破同步成立，进入重点研究阶段。',
    )
    expect(tooltipContents).toContain('短期趋势转弱，暂停新增关注，等待趋势恢复或进一步退出。')
  })

  it('switches to the candidate workbench after router navigation', async () => {
    const candidate = {
      fundCode: '005825',
      name: '申万菱信智能驱动股票',
      category: 'EQUITY',
      fundManager: '卜忠林',
      weekDate: '2026-07-10',
      state: 'CONFIRMED',
      stateReason: '趋势确认',
      adjustedNav: 12.4,
      return4w: 0.2,
      return13w: 0.8,
      return26w: 1.1,
      return52w: 2.7,
      currentDrawdown: -0.01,
      distance52wHigh: -0.01,
      researchScore: 99.4,
      ruleVersion: 'weekly-state-v0.1',
      safeM1Probability: 0.72,
      drawdown12Probability: 0.18,
      m2Probability: 0.31,
      m3Probability: 0.12,
      modelState: 'CONFIRMED',
      modelStateReason: '安全M1概率超过确认阈值且回撤风险受控',
      decisionSource: 'RULE',
      modelVersion: 'probabilistic-trend-v1.0-test',
      topDrivers: [{ feature: 'return_13w', contribution: 0.4 }],
    }
    vi.spyOn(globalThis, 'fetch')
      .mockResolvedValueOnce(
        new Response(
          JSON.stringify({
            ...dashboard,
            activeCandidateCount: 1,
            stateCounts: { ...dashboard.stateCounts, CONFIRMED: 1 },
          }),
          { status: 200 },
        ),
      )
      .mockResolvedValueOnce(new Response(JSON.stringify([candidate]), { status: 200 }))
      .mockResolvedValueOnce(new Response(JSON.stringify([]), { status: 200 }))
      .mockResolvedValueOnce(new Response(JSON.stringify([]), { status: 200 }))
      .mockResolvedValueOnce(new Response(JSON.stringify([]), { status: 200 }))

    const router = createRouter({ history: createMemoryHistory(), routes })
    await router.push('/')
    await router.isReady()
    const wrapper = mount(App, { global: { plugins: [TDesign, router] } })
    await flushPromises()

    await router.push({ name: 'candidates' })
    await flushPromises()

    expect(wrapper.find('h1').text()).toBe('主升候选池')
    expect(router.currentRoute.value.path).toBe('/candidates')
    expect(wrapper.text()).toContain('WEEKLY CANDIDATE WORKBENCH')
    expect(wrapper.text()).toContain('申万菱信智能驱动股票')
    expect(wrapper.text()).toContain('安全M1概率')
    expect(wrapper.text()).toContain('筛选结果')
  })

  it('supports opening the candidate route directly', async () => {
    vi.spyOn(globalThis, 'fetch')
      .mockResolvedValueOnce(new Response(JSON.stringify(dashboard), { status: 200 }))
      .mockResolvedValueOnce(new Response(JSON.stringify([]), { status: 200 }))
      .mockResolvedValueOnce(new Response(JSON.stringify([]), { status: 200 }))
      .mockResolvedValueOnce(new Response(JSON.stringify([]), { status: 200 }))
      .mockResolvedValueOnce(new Response(JSON.stringify([]), { status: 200 }))
    const router = createRouter({ history: createMemoryHistory(), routes })
    await router.push('/candidates')
    await router.isReady()

    const wrapper = mount(App, { global: { plugins: [TDesign, router] } })
    await flushPromises()

    expect(router.currentRoute.value.name).toBe('candidates')
    expect(wrapper.find('h1').text()).toBe('主升候选池')
    expect(wrapper.text()).toContain('WEEKLY CANDIDATE WORKBENCH')
  })

  it('keeps the originating menu selected when opening a fund detail', async () => {
    vi.spyOn(globalThis, 'fetch')
      .mockResolvedValueOnce(new Response(JSON.stringify(dashboard), { status: 200 }))
      .mockResolvedValueOnce(new Response(JSON.stringify([]), { status: 200 }))
      .mockResolvedValueOnce(new Response(JSON.stringify([]), { status: 200 }))
      .mockResolvedValueOnce(new Response(JSON.stringify([]), { status: 200 }))
      .mockResolvedValueOnce(new Response(JSON.stringify([]), { status: 200 }))
      .mockResolvedValueOnce(
        new Response(
          JSON.stringify({
            fundCode: '001105',
            name: '信澳转型创新股票',
            category: 'EQUITY',
            primaryShareCode: '001105',
            inceptionDate: '2015-04-15',
            fundManager: '朱然',
            lifecycleStatus: 'ACTIVE',
            snapshots: [],
          }),
          { status: 200 },
        ),
      )

    const router = createRouter({ history: createMemoryHistory(), routes })
    await router.push('/candidates')
    await router.isReady()
    const wrapper = mount(App, { global: { plugins: [TDesign, router] } })
    await flushPromises()

    expect(wrapper.find('.t-menu__item.t-is-active').text()).toContain('主升候选池')

    await router.push('/funds/001105')
    await flushPromises()

    expect(wrapper.find('.t-menu__item.t-is-active').text()).toContain('主升候选池')
  })
})
