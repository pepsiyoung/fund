<script setup lang="ts">
import { computed } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import type { DashboardSummary, FundCandidate, FundUniverseItem } from '@/types/research'

defineProps<{
  dashboard: DashboardSummary | null
  candidates: FundCandidate[]
  universe: FundUniverseItem[]
}>()

const route = useRoute()
const router = useRouter()
const title = computed(() => String(route.meta.title || '功能'))
</script>

<template>
  <t-card class="planned-page" :bordered="false">
    <t-empty type="maintenance" :title="`${title}正在建设中`" description="当前阶段先完成研究首页与主升候选池。">
      <template #action><t-button theme="primary" @click="router.push({ name: 'dashboard' })">返回研究首页</t-button></template>
    </t-empty>
  </t-card>
</template>
