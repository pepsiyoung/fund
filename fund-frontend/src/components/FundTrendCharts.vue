<script setup lang="ts">
import { computed, nextTick, onBeforeUnmount, onMounted, ref, watch } from 'vue'
import { LineChart } from 'echarts/charts'
import {
  DataZoomComponent,
  GridComponent,
  LegendComponent,
  MarkAreaComponent,
  TooltipComponent,
} from 'echarts/components'
import { init, use, type ECharts, type EChartsCoreOption } from 'echarts/core'
import { CanvasRenderer } from 'echarts/renderers'

import type { FundSnapshot, TrendState } from '@/types/research'

use([
  LineChart,
  DataZoomComponent,
  GridComponent,
  LegendComponent,
  MarkAreaComponent,
  TooltipComponent,
  CanvasRenderer,
])

const props = defineProps<{ snapshots: FundSnapshot[] }>()

const navElement = ref<HTMLDivElement | null>(null)
const drawdownElement = ref<HTMLDivElement | null>(null)
const selectedWeeks = ref(104)
let navChart: ECharts | null = null
let drawdownChart: ECharts | null = null

const ranges = [
  { label: '半年', weeks: 26 },
  { label: '1年', weeks: 52 },
  { label: '2年', weeks: 104 },
]

const visibleSnapshots = computed(() => props.snapshots.slice(-selectedWeeks.value))

const stateColors: Record<TrendState, string> = {
  OUTSIDE: 'rgba(148, 163, 184, 0.05)',
  PREPARING: 'rgba(48, 111, 232, 0.07)',
  CONFIRMED: 'rgba(26, 169, 117, 0.09)',
  HOLDING: 'rgba(22, 134, 95, 0.07)',
  COOLING: 'rgba(230, 152, 53, 0.09)',
  EXITED: 'rgba(198, 92, 92, 0.08)',
  EVENT_EXIT: 'rgba(198, 92, 92, 0.1)',
}

function stateAreas(rows: FundSnapshot[]) {
  if (!rows.length) return []
  const areas: Array<[{ xAxis: string; itemStyle: { color: string } }, { xAxis: string }]> = []
  let start = 0
  for (let index = 1; index <= rows.length; index += 1) {
    if (index === rows.length || rows[index]?.state !== rows[start]?.state) {
      const state = rows[start]!.state
      areas.push([
        { xAxis: rows[start]!.weekDate, itemStyle: { color: stateColors[state] } },
        { xAxis: rows[index - 1]!.weekDate },
      ])
      start = index
    }
  }
  return areas
}

function baseAxis() {
  return {
    type: 'category' as const,
    boundaryGap: false,
    axisLine: { lineStyle: { color: '#d9e1e8' } },
    axisTick: { show: false },
    axisLabel: { color: '#8391a2', fontSize: 11, hideOverlap: true },
  }
}

function renderCharts() {
  const rows = visibleSnapshots.value
  if (!rows.length || !navElement.value || !drawdownElement.value) return
  navChart ||= init(navElement.value)
  drawdownChart ||= init(drawdownElement.value)

  const dates = rows.map((row) => row.weekDate)
  const navOption: EChartsCoreOption = {
    animationDuration: 450,
    color: ['#246bfd', '#13a8b7', '#8b67d8', '#e69835'],
    grid: { left: 56, right: 24, top: 50, bottom: 68 },
    legend: {
      top: 8,
      right: 16,
      itemWidth: 18,
      itemHeight: 3,
      textStyle: { color: '#64748b', fontSize: 11 },
    },
    tooltip: {
      trigger: 'axis',
      axisPointer: { type: 'cross', label: { backgroundColor: '#22314a' } },
      backgroundColor: 'rgba(17, 30, 50, 0.94)',
      borderWidth: 0,
      textStyle: { color: '#f8fafc' },
    },
    xAxis: { ...baseAxis(), data: dates },
    yAxis: {
      type: 'value',
      scale: true,
      axisLabel: { color: '#8391a2', formatter: (value: number) => value.toFixed(2) },
      splitLine: { lineStyle: { color: '#edf1f5' } },
    },
    dataZoom: [
      { type: 'inside', xAxisIndex: 0, filterMode: 'none' },
      {
        type: 'slider',
        xAxisIndex: 0,
        height: 18,
        bottom: 18,
        borderColor: 'transparent',
        backgroundColor: '#eef2f6',
        fillerColor: 'rgba(36, 107, 253, 0.14)',
        handleStyle: { color: '#246bfd' },
        showDetail: false,
      },
    ],
    series: [
      {
        name: '复权净值',
        type: 'line',
        data: rows.map((row) => row.adjustedNav),
        showSymbol: false,
        smooth: 0.12,
        lineStyle: { width: 2.6 },
        areaStyle: { color: 'rgba(36, 107, 253, 0.06)' },
        markArea: { silent: true, label: { show: false }, data: stateAreas(rows) },
      },
      {
        name: 'MA13',
        type: 'line',
        data: rows.map((row) => row.ma13w),
        showSymbol: false,
        connectNulls: true,
        lineStyle: { width: 1.4 },
      },
      {
        name: 'MA26',
        type: 'line',
        data: rows.map((row) => row.ma26w),
        showSymbol: false,
        connectNulls: true,
        lineStyle: { width: 1.4 },
      },
      {
        name: 'MA52',
        type: 'line',
        data: rows.map((row) => row.ma52w),
        showSymbol: false,
        connectNulls: true,
        lineStyle: { width: 1.4, type: 'dashed' },
      },
    ],
  }

  const drawdownOption: EChartsCoreOption = {
    animationDuration: 450,
    color: ['#d65f5f', '#e5a143'],
    grid: { left: 56, right: 24, top: 44, bottom: 38 },
    legend: {
      top: 5,
      right: 16,
      itemWidth: 18,
      itemHeight: 3,
      textStyle: { color: '#64748b', fontSize: 11 },
    },
    tooltip: {
      trigger: 'axis',
      valueFormatter: (value: number) => `${(value * 100).toFixed(1)}%`,
      backgroundColor: 'rgba(17, 30, 50, 0.94)',
      borderWidth: 0,
      textStyle: { color: '#f8fafc' },
    },
    xAxis: { ...baseAxis(), data: dates },
    yAxis: {
      type: 'value',
      max: 0,
      axisLabel: { color: '#8391a2', formatter: (value: number) => `${(value * 100).toFixed(0)}%` },
      splitLine: { lineStyle: { color: '#edf1f5' } },
    },
    dataZoom: [{ type: 'inside', xAxisIndex: 0, filterMode: 'none' }],
    series: [
      {
        name: '历史高点回撤',
        type: 'line',
        data: rows.map((row) => row.currentDrawdown),
        showSymbol: false,
        lineStyle: { width: 2 },
        areaStyle: { color: 'rgba(214, 95, 95, 0.12)' },
      },
      {
        name: '距52周高点',
        type: 'line',
        data: rows.map((row) => row.distance52wHigh),
        showSymbol: false,
        lineStyle: { width: 1.4, type: 'dashed' },
      },
    ],
  }

  navChart.setOption(navOption, true)
  drawdownChart.setOption(drawdownOption, true)
}

function resizeCharts() {
  navChart?.resize()
  drawdownChart?.resize()
}

watch([visibleSnapshots, selectedWeeks], async () => {
  await nextTick()
  renderCharts()
})

onMounted(() => {
  renderCharts()
  window.addEventListener('resize', resizeCharts)
})

onBeforeUnmount(() => {
  window.removeEventListener('resize', resizeCharts)
  navChart?.dispose()
  drawdownChart?.dispose()
  navChart = null
  drawdownChart = null
})
</script>

<template>
  <div class="fund-charts">
    <div class="chart-toolbar">
      <div>
        <span class="eyebrow">TREND STRUCTURE</span>
        <h3>复权净值与趋势均线</h3>
      </div>
      <t-radio-group v-model="selectedWeeks" variant="default-filled" size="small">
        <t-radio-button v-for="range in ranges" :key="range.weeks" :value="range.weeks">
          {{ range.label }}
        </t-radio-button>
      </t-radio-group>
    </div>
    <div ref="navElement" class="trend-chart" role="img" aria-label="基金复权净值和周均线趋势图"></div>

    <div class="chart-subheading">
      <div><span class="eyebrow">DRAWDOWN CONTROL</span><h3>回撤与高点距离</h3></div>
      <span>支持滚轮缩放与拖动查看</span>
    </div>
    <div ref="drawdownElement" class="drawdown-chart" role="img" aria-label="基金历史回撤曲线图"></div>
  </div>
</template>
