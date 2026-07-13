import { afterEach, describe, expect, it, vi } from 'vitest'
import { flushPromises, mount } from '@vue/test-utils'
import TDesign from 'tdesign-vue-next'
import { createMemoryHistory, createRouter } from 'vue-router'

import FundDetailView from '@/views/FundDetailView.vue'

describe('FundDetailView', () => {
  afterEach(() => vi.restoreAllMocks())

  it('loads the fund profile and renders research context', async () => {
    vi.spyOn(globalThis, 'fetch').mockResolvedValueOnce(
      new Response(
        JSON.stringify({
          fundCode: '001105',
          name: '信澳转型创新股票',
          category: 'EQUITY',
          primaryShareCode: '001105',
          inceptionDate: '2015-04-15',
          fundManager: '朱然',
          lifecycleStatus: 'ACTIVE',
          snapshots: [
            {
              weekDate: '2026-07-03',
              adjustedNav: 2.5,
              return4w: 0.12,
              return13w: 0.48,
              return26w: 0.8,
              return52w: 1.9,
              currentDrawdown: -0.03,
              distance52wHigh: -0.03,
              ma13w: 2.1,
              ma26w: 1.8,
              ma52w: 1.4,
              state: 'HOLDING',
              stateReason: '趋势仍在延续',
            },
            {
              weekDate: '2026-07-10',
              adjustedNav: 2.42,
              return4w: 0.08,
              return13w: 0.46,
              return26w: 0.82,
              return52w: 1.99,
              currentDrawdown: -0.09,
              distance52wHigh: -0.09,
              ma13w: 2.2,
              ma26w: 1.9,
              ma52w: 1.5,
              state: 'COOLING',
              stateReason: '短期趋势转弱',
            },
          ],
        }),
        { status: 200 },
      ),
    )

    const router = createRouter({
      history: createMemoryHistory(),
      routes: [{ path: '/funds/:fundCode', name: 'fund-detail', component: FundDetailView }],
    })
    await router.push('/funds/001105')
    await router.isReady()

    const wrapper = mount(FundDetailView, {
      props: {
        candidates: [],
        universe: [],
        riskAlerts: [],
      },
      global: {
        plugins: [TDesign, router],
        stubs: { FundTrendCharts: true },
      },
    })
    await flushPromises()

    expect(wrapper.text()).toContain('信澳转型创新股票')
    expect(wrapper.text()).toContain('最新复权净值')
    expect(wrapper.text()).toContain('2.4200')
    expect(wrapper.text()).toContain('状态变化时间线')
    expect(wrapper.text()).toContain('持有')
    expect(wrapper.text()).toContain('降温')
    expect(globalThis.fetch).toHaveBeenCalledWith(
      '/api/v1/research/funds/001105',
      expect.any(Object),
    )
  })
})
