<template>
  <div class="line-wrap">
    <svg
      v-if="points.length"
      :viewBox="`0 0 ${width} ${height}`"
      class="line-svg"
      role="img"
      :aria-label="ariaLabel"
    >
      <!-- y grid -->
      <g v-for="g in yGuides" :key="'g' + g.y">
        <line :x1="pad.l" :y1="g.y" :x2="width - pad.r" :y2="g.y" class="grid" />
        <text :x="pad.l - 8" :y="g.y + 4" class="axis-label" text-anchor="end">{{ g.text }}</text>
      </g>
      <!-- x labels -->
      <text
        v-for="(p, i) in points"
        :key="'x' + i"
        :x="p.x"
        :y="height - 10"
        class="axis-label"
        text-anchor="middle"
      >
        {{ p.label }}
      </text>
      <polyline :points="linePoints" class="line" fill="none" />
      <polygon v-if="areaPoints" :points="areaPoints" class="area" />
      <g v-for="(p, i) in points" :key="'d' + i">
        <circle :cx="p.x" :cy="p.y" r="4.5" class="dot" />
        <title>{{ p.title }}</title>
        <text :x="p.x" :y="p.y - 10" class="val" text-anchor="middle">{{ p.score }}</text>
      </g>
    </svg>
    <el-empty v-else description="暂无已评分的面试记录" :image-size="64" />
  </div>
</template>

<script setup lang="ts">
import { computed } from 'vue'

export type TrendItem = {
  label: string
  total_score: number | null
  position?: string
  finished_at?: string | null
  session_id?: number
}

const props = withDefaults(
  defineProps<{
    data: TrendItem[]
    width?: number
    height?: number
    ariaLabel?: string
  }>(),
  { width: 560, height: 240, ariaLabel: '最近面试成绩折线图' },
)

const pad = { t: 28, r: 20, b: 36, l: 40 }

const points = computed(() => {
  const rows = (props.data || []).filter((d) => d.total_score != null)
  const n = rows.length
  if (!n) return [] as Array<{ x: number; y: number; score: number; label: string; title: string }>
  const plotW = props.width - pad.l - pad.r
  const plotH = props.height - pad.t - pad.b
  return rows.map((d, i) => {
    const score = Number(d.total_score)
    const x = n === 1 ? pad.l + plotW / 2 : pad.l + (plotW * i) / (n - 1)
    const y = pad.t + plotH * (1 - Math.max(0, Math.min(100, score)) / 100)
    return {
      x,
      y,
      score: Math.round(score * 10) / 10,
      label: d.label || `#${i + 1}`,
      title: `${d.finished_at || d.label}｜${d.position || '面试'}｜${score} 分`,
    }
  })
})

const linePoints = computed(() => points.value.map((p) => `${p.x},${p.y}`).join(' '))

const areaPoints = computed(() => {
  const pts = points.value
  if (pts.length < 2) return ''
  const baseY = props.height - pad.b
  const first = pts[0]
  const last = pts[pts.length - 1]
  return `${first.x},${baseY} ${linePoints.value} ${last.x},${baseY}`
})

const yGuides = computed(() => {
  const plotH = props.height - pad.t - pad.b
  return [0, 25, 50, 75, 100].map((v) => ({
    text: String(v),
    y: pad.t + plotH * (1 - v / 100),
  }))
})
</script>

<style scoped>
.line-wrap {
  width: 100%;
  min-height: 200px;
}
.line-svg {
  width: 100%;
  height: auto;
  display: block;
}
.grid {
  stroke: #e5e7eb;
  stroke-width: 1;
}
.axis-label {
  font-size: 11px;
  fill: #9ca3af;
}
.line {
  stroke: #0f766e;
  stroke-width: 2.5;
  stroke-linejoin: round;
  stroke-linecap: round;
}
.area {
  fill: rgba(15, 118, 110, 0.1);
}
.dot {
  fill: #0f766e;
  stroke: #fff;
  stroke-width: 2;
}
.val {
  font-size: 11px;
  fill: #0f766e;
  font-weight: 700;
}
</style>
