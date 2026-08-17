<template>
  <div class="radar-panel">
    <div
      ref="wrapRef"
      class="radar-wrap"
      @mouseleave="onWrapLeave"
    >
      <svg
        :viewBox="`${-pad} ${-pad} ${size + pad * 2} ${size + pad * 2}`"
        class="radar-svg"
        role="img"
        aria-label="简历分析雷达图"
      >
        <g v-for="ring in rings" :key="'r' + ring">
          <polygon :points="polygonPoints(ring)" class="radar-grid" />
        </g>
        <line
          v-for="(p, i) in axisEnds"
          :key="'a' + i"
          :x1="cx"
          :y1="cy"
          :x2="p.x"
          :y2="p.y"
          class="radar-axis"
        />
        <path
          v-for="(hit, i) in hitPaths"
          :key="'h' + i"
          :d="hit.d"
          class="radar-hit"
          :class="{ active: activeIndex === i }"
          @mouseenter="setHover(i)"
          @click.stop="togglePin(i)"
        />
        <polygon :points="valuePoints" class="radar-area" />
        <circle
          v-for="(p, i) in valueCoords"
          :key="'d' + i"
          :cx="p.x"
          :cy="p.y"
          :r="activeIndex === i ? 5.5 : 4"
          class="radar-dot"
          :class="{ active: activeIndex === i }"
          @mouseenter="setHover(i)"
          @click.stop="togglePin(i)"
        />
        <text
          v-for="(lab, i) in labelPositions"
          :key="'l' + i"
          :x="lab.x"
          :y="lab.y"
          class="radar-label"
          :class="{ active: activeIndex === i }"
          :text-anchor="lab.anchor"
          dominant-baseline="middle"
          @mouseenter="setHover(i)"
          @click.stop="togglePin(i)"
        >
          {{ lab.name }}
          <tspan v-if="showScore" :x="lab.x" dy="15" class="radar-score">{{ lab.score }}</tspan>
        </text>
      </svg>
    </div>
    <p class="radar-hint">悬停或点击维度，在附近查看分析建议</p>

    <Teleport to="body">
      <Transition name="tip-fade">
        <div
          v-if="activeTip"
          class="radar-tip-float"
          :class="`side-${activeTip.side}`"
          :style="activeTip.style"
          @mouseenter="tipHovering = true"
          @mouseleave="onTipLeave"
        >
          <div class="tip-arrow" />
          <div class="tip-head">
            <span class="tip-name">{{ activeTip.fullName }}</span>
            <span class="tip-score">{{ activeTip.score }}</span>
          </div>
          <p class="tip-body">{{ activeTip.text }}</p>
        </div>
      </Transition>
    </Teleport>
  </div>
</template>

<script setup lang="ts">
import { computed, nextTick, onBeforeUnmount, onMounted, ref, watch } from 'vue'

const props = withDefaults(
  defineProps<{
    scores: Record<string, number>
    analyses?: Record<string, string>
    size?: number
    showScore?: boolean
  }>(),
  { size: 280, showScore: true, analyses: () => ({}) },
)

const ORDER = ['整体完整性', '岗位匹配度与针对性', '项目深度', '成果密度与量化程度'] as const
const SHORT: Record<string, string> = {
  整体完整性: '整体完整性',
  岗位匹配度与针对性: '岗位匹配',
  项目深度: '项目深度',
  成果密度与量化程度: '成果量化',
}

const pad = 56
const wrapRef = ref<HTMLElement | null>(null)
const hoverIndex = ref<number | null>(null)
const pinnedIndex = ref<number | null>(null)
const tipHovering = ref(false)
const anchorScreen = ref<{ x: number; y: number; side: 'top' | 'right' | 'bottom' | 'left' } | null>(
  null,
)

const cx = computed(() => props.size / 2)
const cy = computed(() => props.size / 2)
const radius = computed(() => props.size * 0.34)
const rings = [0.25, 0.5, 0.75, 1]
const vbSize = computed(() => props.size + pad * 2)

const activeIndex = computed(() =>
  hoverIndex.value != null ? hoverIndex.value : pinnedIndex.value,
)

function angleOf(i: number, n: number) {
  return -Math.PI / 2 + (i * 2 * Math.PI) / n
}

function pointAt(ratio: number, i: number, n: number) {
  const a = angleOf(i, n)
  const r = radius.value * ratio
  return { x: cx.value + r * Math.cos(a), y: cy.value + r * Math.sin(a) }
}

function polygonPoints(ratio: number) {
  const n = ORDER.length
  return ORDER.map((_, i) => {
    const p = pointAt(ratio, i, n)
    return `${p.x},${p.y}`
  }).join(' ')
}

const axisEnds = computed(() => ORDER.map((_, i) => pointAt(1, i, ORDER.length)))

const valueCoords = computed(() =>
  ORDER.map((name, i) => {
    const raw = Number(props.scores?.[name] ?? 0)
    const score = Math.max(0, Math.min(100, Number.isFinite(raw) ? raw : 0))
    return pointAt(score / 100, i, ORDER.length)
  }),
)

const valuePoints = computed(() => valueCoords.value.map((p) => `${p.x},${p.y}`).join(' '))

const labelPositions = computed(() =>
  ORDER.map((name, i) => {
    const a = angleOf(i, ORDER.length)
    const cos = Math.cos(a)
    const sin = Math.sin(a)
    const ratio = Math.abs(cos) > 0.5 ? 1.48 : 1.42
    const p = pointAt(ratio, i, ORDER.length)
    let anchor: 'start' | 'middle' | 'end' = 'middle'
    if (cos > 0.35) anchor = 'start'
    else if (cos < -0.35) anchor = 'end'
    const y = p.y + (sin > 0.35 ? 2 : sin < -0.35 ? -2 : 0)
    const raw = Number(props.scores?.[name] ?? 0)
    return {
      name: SHORT[name] || name,
      score: Math.round(Math.max(0, Math.min(100, Number.isFinite(raw) ? raw : 0))),
      x: p.x,
      y,
      anchor,
    }
  }),
)

const hitPaths = computed(() => {
  const n = ORDER.length
  const r = radius.value * 1.08
  return ORDER.map((_, i) => {
    const a0 = angleOf(i, n) - Math.PI / n
    const a1 = angleOf(i, n) + Math.PI / n
    const x0 = cx.value + r * Math.cos(a0)
    const y0 = cy.value + r * Math.sin(a0)
    const x1 = cx.value + r * Math.cos(a1)
    const y1 = cy.value + r * Math.sin(a1)
    return {
      d: `M ${cx.value} ${cy.value} L ${x0} ${y0} A ${r} ${r} 0 0 1 ${x1} ${y1} Z`,
    }
  })
})

function resolveSide(i: number): 'top' | 'right' | 'bottom' | 'left' {
  const a = angleOf(i, ORDER.length)
  const cos = Math.cos(a)
  const sin = Math.sin(a)
  if (Math.abs(cos) >= Math.abs(sin)) return cos >= 0 ? 'right' : 'left'
  return sin >= 0 ? 'bottom' : 'top'
}

function updateAnchor() {
  const i = activeIndex.value
  const el = wrapRef.value
  if (i == null || !el) {
    anchorScreen.value = null
    return
  }
  const rect = el.getBoundingClientRect()
  const p = pointAt(1.18, i, ORDER.length)
  const x = rect.left + ((p.x + pad) / vbSize.value) * rect.width
  const y = rect.top + ((p.y + pad) / vbSize.value) * rect.height
  anchorScreen.value = { x, y, side: resolveSide(i) }
}

const activeTip = computed(() => {
  const i = activeIndex.value
  if (i == null || !anchorScreen.value) return null
  const name = ORDER[i]
  const lab = labelPositions.value[i]
  const text = (props.analyses?.[name] || '').trim() || '暂无该维度的分析建议'
  const { x, y, side } = anchorScreen.value
  return {
    fullName: name,
    score: lab.score,
    text,
    side,
    style: {
      left: `${x}px`,
      top: `${y}px`,
    },
  }
})

function setHover(i: number) {
  hoverIndex.value = i
  nextTick(updateAnchor)
}

function togglePin(i: number) {
  pinnedIndex.value = pinnedIndex.value === i ? null : i
  hoverIndex.value = i
  nextTick(updateAnchor)
}

function onWrapLeave() {
  // 移入气泡时不关闭
  window.setTimeout(() => {
    if (tipHovering.value) return
    hoverIndex.value = null
    if (pinnedIndex.value == null) anchorScreen.value = null
    else updateAnchor()
  }, 60)
}

function onTipLeave() {
  tipHovering.value = false
  hoverIndex.value = null
  if (pinnedIndex.value == null) anchorScreen.value = null
}

watch(activeIndex, () => nextTick(updateAnchor))

onMounted(() => {
  window.addEventListener('scroll', updateAnchor, true)
  window.addEventListener('resize', updateAnchor)
})

onBeforeUnmount(() => {
  window.removeEventListener('scroll', updateAnchor, true)
  window.removeEventListener('resize', updateAnchor)
})
</script>

<style scoped>
.radar-panel {
  width: 100%;
}
.radar-wrap {
  position: relative;
  width: min(100%, 420px);
  margin: 0 auto;
}
.radar-svg {
  display: block;
  width: 100%;
  height: auto;
  overflow: visible;
}
.radar-grid {
  fill: none;
  stroke: #d1d5db;
  stroke-width: 1;
}
.radar-axis {
  stroke: #e5e7eb;
  stroke-width: 1;
}
.radar-hit {
  fill: transparent;
  cursor: pointer;
}
.radar-hit.active {
  fill: rgba(15, 118, 110, 0.08);
}
.radar-area {
  fill: rgba(15, 118, 110, 0.22);
  stroke: #0f766e;
  stroke-width: 2;
  pointer-events: none;
}
.radar-dot {
  fill: #0f766e;
  cursor: pointer;
}
.radar-dot.active {
  fill: #0d9488;
  stroke: #ccfbf1;
  stroke-width: 3;
}
.radar-label {
  font-size: 12px;
  fill: #374151;
  font-weight: 600;
  cursor: pointer;
}
.radar-label.active {
  fill: #0f766e;
}
.radar-score {
  font-size: 11px;
  fill: #0f766e;
  font-weight: 700;
}
.radar-hint {
  margin: 8px 0 0;
  text-align: center;
  font-size: 13px;
  color: #9ca3af;
}
</style>

<style>
/* Teleport 到 body，需非 scoped */
.radar-tip-float {
  position: fixed;
  z-index: 4000;
  width: min(280px, calc(100vw - 24px));
  padding: 12px 14px;
  background: #fff;
  border: 1px solid #99f6e4;
  border-radius: 10px;
  box-shadow: 0 12px 32px rgba(15, 118, 110, 0.18);
  pointer-events: auto;
}
.radar-tip-float.side-right {
  transform: translate(12px, -50%);
}
.radar-tip-float.side-left {
  transform: translate(calc(-100% - 12px), -50%);
}
.radar-tip-float.side-top {
  transform: translate(-50%, calc(-100% - 12px));
}
.radar-tip-float.side-bottom {
  transform: translate(-50%, 12px);
}
.radar-tip-float .tip-arrow {
  position: absolute;
  width: 10px;
  height: 10px;
  background: #fff;
  border-left: 1px solid #99f6e4;
  border-top: 1px solid #99f6e4;
}
.radar-tip-float.side-right .tip-arrow {
  left: -6px;
  top: 50%;
  transform: translateY(-50%) rotate(-45deg);
}
.radar-tip-float.side-left .tip-arrow {
  right: -6px;
  top: 50%;
  transform: translateY(-50%) rotate(135deg);
}
.radar-tip-float.side-top .tip-arrow {
  left: 50%;
  bottom: -6px;
  transform: translateX(-50%) rotate(-135deg);
}
.radar-tip-float.side-bottom .tip-arrow {
  left: 50%;
  top: -6px;
  transform: translateX(-50%) rotate(45deg);
}
.radar-tip-float .tip-head {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 10px;
  margin-bottom: 6px;
}
.radar-tip-float .tip-name {
  font-weight: 700;
  color: #0f766e;
  font-size: 13px;
  line-height: 1.3;
}
.radar-tip-float .tip-score {
  flex-shrink: 0;
  min-width: 32px;
  text-align: center;
  padding: 2px 8px;
  border-radius: 999px;
  background: #0f766e;
  color: #fff;
  font-size: 12px;
  font-weight: 700;
}
.radar-tip-float .tip-body {
  margin: 0;
  color: #374151;
  font-size: 12.5px;
  line-height: 1.65;
  white-space: pre-wrap;
  max-height: 180px;
  overflow-y: auto;
}
.tip-fade-enter-active,
.tip-fade-leave-active {
  transition: opacity 0.15s ease;
}
.tip-fade-enter-from,
.tip-fade-leave-to {
  opacity: 0;
}
</style>
