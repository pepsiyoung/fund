import { afterEach, describe, expect, it, vi } from 'vitest'
import { flushPromises, mount } from '@vue/test-utils'
import TDesign from 'tdesign-vue-next'

import App from '../App.vue'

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

    const wrapper = mount(App, { global: { plugins: [TDesign] } })
    await flushPromises()

    expect(wrapper.text()).toContain('基金主升趋势研究')
    expect(wrapper.text()).toContain('研究数据尚未导入')
    expect(wrapper.text()).toContain('暂无候选数据')
  })
})
