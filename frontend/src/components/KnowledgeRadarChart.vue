<template>
  <div class="radar-panel">
    <div
      ref="wrapRef"
      class="radar-wrap"
      @mouseleave="onWrapLeave"
    >
      <svg
        v-if="labels.length >= 3"
        :viewBox="`${-pad} ${-pad} ${size + pad * 2} ${size + pad * 2}`"
        class="radar-svg"
        role="img"
        :aria-label="ariaLabel"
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
        />
        <polygon :points="valuePoints" class="radar-area" />
        <circle
          v-for="(p, i) in valueCoords"
          :key="'d' + i"
          :cx="p.x"
          :cy="p.y"
          :r="activeIndex === i ? 5.5 : 3.5"
          class="radar-dot"
          :class="{ active: activeIndex === i }"
          @mouseenter="setHover(i)"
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
        >
          {{ lab.name }}
          <tspan :x="lab.x" :dy="lab.scoreDy" class="radar-score">{{ lab.score }}</tspan>
        </text>
      </svg>
      <el-empty v-else description="暂无足够的维度数据生成雷达图" :image-size="64" />
    </div>

    <Teleport to="body">
      <div
        v-if="activeTip"
        class="knowledge-radar-tip"
        :class="`side-${activeTip.side}`"
        :style="activeTip.style"
        @mouseenter="tipHovering = true"
        @mouseleave="onTipLeave"
      >
        <div class="tip-arrow" />
        <div class="tip-head">
          <span class="tip-name">{{ activeTip.name }}</span>
          <span class="tip-score">{{ activeTip.score }}</span>
        </div>
        <p class="tip-lead">{{ activeTip.lead }}</p>
        <ul class="tip-list">
          <li v-for="(item, idx) in activeTip.items" :key="idx">{{ item }}</li>
        </ul>
      </div>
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
    ariaLabel?: string
  }>(),
  { size: 330, ariaLabel: '能力维度雷达图', analyses: () => ({}) },
)

const pad = 78
const rings = [0.25, 0.5, 0.75, 1]
const LABEL_OUTSET = 26

const wrapRef = ref<HTMLElement | null>(null)
const hoverIndex = ref<number | null>(null)
const tipHovering = ref(false)
const anchorScreen = ref<{ x: number; y: number; side: 'top' | 'right' | 'bottom' | 'left' } | null>(
  null,
)

const labels = computed(() => {
  const entries = Object.entries(props.scores || {})
    .map(([name, score]) => ({
      name,
      score: Math.round(Math.max(0, Number(score) || 0) * 10) / 10,
    }))
    .filter((x) => x.name)
  return entries.slice(0, 8)
})

const maxScale = computed(() => {
  const vals = labels.value.map((l) => l.score)
  if (!vals.length) return 100
  const peak = Math.max(...vals, 0)
  if (peak <= 0) return 10
  const target = peak * 1.25
  const steps = [5, 10, 15, 20, 25, 30, 40, 50, 60, 80, 100]
  for (const s of steps) {
    if (target <= s) return s
  }
  return Math.ceil(target / 10) * 10
})

const cx = computed(() => props.size / 2)
const cy = computed(() => props.size / 2)
const radius = computed(() => props.size * 0.36)
const vbSize = computed(() => props.size + pad * 2)
const activeIndex = computed(() => hoverIndex.value)

function angleOf(i: number, n: number) {
  return -Math.PI / 2 + (i * 2 * Math.PI) / n
}

function pointAt(ratio: number, i: number, n: number) {
  const a = angleOf(i, n)
  const r = radius.value * Math.max(0, Math.min(1, ratio))
  return { x: cx.value + r * Math.cos(a), y: cy.value + r * Math.sin(a) }
}

function polygonPoints(ratio: number) {
  const n = labels.value.length
  return labels.value
    .map((_, i) => {
      const p = pointAt(ratio, i, n)
      return `${p.x},${p.y}`
    })
    .join(' ')
}

const axisEnds = computed(() => {
  const n = labels.value.length
  return labels.value.map((_, i) => pointAt(1, i, n))
})

const valueCoords = computed(() => {
  const n = labels.value.length
  const scale = maxScale.value || 100
  return labels.value.map((lab, i) => pointAt(lab.score / scale, i, n))
})

const valuePoints = computed(() => valueCoords.value.map((p) => `${p.x},${p.y}`).join(' '))

const labelPositions = computed(() => {
  const n = labels.value.length
  return labels.value.map((lab, i) => {
    const a = angleOf(i, n)
    const cos = Math.cos(a)
    const sin = Math.sin(a)
    const rim = pointAt(1, i, n)
    const extra = Math.abs(cos) > 0.55 ? 6 : Math.abs(sin) > 0.85 ? 10 : 0
    const x = rim.x + cos * (LABEL_OUTSET + extra)
    const y = rim.y + sin * (LABEL_OUTSET + extra)
    let anchor: 'start' | 'middle' | 'end' = 'middle'
    if (cos > 0.4) anchor = 'start'
    else if (cos < -0.4) anchor = 'end'
    return {
      name: lab.name,
      score: lab.score,
      x,
      y: sin > 0.55 ? y + 4 : sin < -0.55 ? y - 2 : y,
      anchor,
      scoreDy: 15,
    }
  })
})

const hitPaths = computed(() => {
  const n = labels.value.length
  if (!n) return [] as { d: string }[]
  const r = radius.value * 1.12
  return labels.value.map((_, i) => {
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

type Level = 'weak' | 'mid' | 'strong'

function levelOf(score: number): Level {
  const scale = maxScale.value || 100
  const ratio = scale > 0 ? score / scale : 0
  if (ratio < 0.4) return 'weak'
  if (ratio < 0.7) return 'mid'
  return 'strong'
}

type TipPack = { lead: Record<Level, string>; items: Record<Level, string[]> }

const DIM_TIPS: Record<string, TipPack> = {
  技术深度: {
    lead: {
      weak: '技术深度偏弱，需要讲出可验证的技术判断。',
      mid: '技术深度尚可，补齐取舍过程与验证方式。',
      strong: '技术深度相对较好，继续用对比方案巩固。',
    },
    items: {
      weak: [
        '准备：背景 → 难点 → 方案对比 → 选型原因',
        '每个技术点补一句「怎么验证」',
        '少报框架名，多说解决了什么问题',
      ],
      mid: [
        '原理题练「是什么→为什么→怎么用」',
        '准备 2 个可追问的深挖点',
        '回答里给出耗时/QPS/错误率等数字',
      ],
      strong: [
        '准备 1～2 个可展开 3 分钟的深挖案例',
        '把技术决策翻译成业务收益',
        '练 90 秒讲清一个复杂问题',
      ],
    },
  },
  岗位匹配度: {
    lead: {
      weak: '岗位匹配偏弱，回答还不够贴 JD。',
      mid: '匹配度一般，关键词与职责扣得还不够紧。',
      strong: '岗位匹配较好，继续用岗位语言包装成果。',
    },
    items: {
      weak: [
        '对照 JD 圈 5 个必备技能并对应经历',
        '自我介绍：岗位 → 相关经历 → 可上手能力',
        '项目结尾点明与岗位职责的关系',
      ],
      mid: [
        '优先讲和岗位最相关的 2 个模块',
        '回答中点名 JD 关键词',
        '准备 60 秒「为什么适合该岗位」',
      ],
      strong: [
        '补充行业/业务场景理解',
        '准备「到岗 30 天能做什么」',
        '用岗位语言复述成果',
      ],
    },
  },
  表达清晰度: {
    lead: {
      weak: '表达偏弱，结论不突出，容易绕。',
      mid: '表达基本清楚，结构再固定会更好。',
      strong: '表达较清晰，可继续练限时精炼。',
    },
    items: {
      weak: [
        '先结论，再 2～3 要点，最后收束',
        '单题控制在 1～2 分钟',
        '录音自听，删口头禅和重复',
      ],
      mid: [
        '用「结论/论据/结果」三段式',
        '用首先、其次、因此做过渡',
        '复杂题先复述题意再答',
      ],
      strong: [
        '追问时仍保持条理不跑题',
        '准备可复用开场与收尾句',
        '挑战 60 秒精炼版回答',
      ],
    },
  },
  逻辑性: {
    lead: {
      weak: '逻辑偏弱，因果和取舍交代不足。',
      mid: '逻辑尚可，论证链条还能更完整。',
      strong: '逻辑相对清楚，可练更复杂决策。',
    },
    items: {
      weak: [
        '经历题统一用 STAR',
        '每个行动补「为什么这么做」',
        '先列 3 个要点再开口',
      ],
      mid: [
        '讲方案时对比至少一个备选',
        '结果量化并归因到行动',
        '练「如果重来一次怎么改」',
      ],
      strong: [
        '练资源冲突等复杂权衡题',
        '主动说明风险与回退策略',
        '用假设—验证—结论讲排障',
      ],
    },
  },
  针对性: {
    lead: {
      weak: '针对性偏弱，容易答偏题。',
      mid: '基本扣题，还可更贴题干关键词。',
      strong: '针对性较好，追问时继续紧扣题意。',
    },
    items: {
      weak: [
        '先一句回应题干再展开',
        '举例必须贴合本题场景',
        '答完自检是否直接回答了提问',
      ],
      mid: [
        '回答中点名题目关键词',
        '不确定范围时先确认再答',
        '追问时回扣原题不跑偏',
      ],
      strong: [
        '先界定边界再展开',
        '准备最短回答 + 可展开层',
        '人事题也扣回岗位与经历',
      ],
    },
  },
  技术题掌握: {
    lead: {
      weak: '技术题均分偏低，先保证实质内容。',
      mid: '技术题中等，按薄弱点补齐并模拟追问。',
      strong: '技术题较好，可兼顾人事与表达。',
    },
    items: {
      weak: [
        '每天练原理题 + 项目深挖题各 1',
        '减少空白 0 分题',
        '对照「技术深度」一起练',
      ],
      mid: [
        '整理近 5 场丢分点成错题本',
        '对薄弱栈做专题突破',
        '做 15 分钟限时追问',
      ],
      strong: [
        '每周至少 1 场技术模拟',
        '增加人事/协作题防偏科',
        '把回答压得更清晰',
      ],
    },
  },
  人事题表现: {
    lead: {
      weak: '人事题偏弱，需要更多可感知事例。',
      mid: '人事题中等，把经历讲成责任与收获。',
      strong: '人事题较好，继续用具体事例巩固。',
    },
    items: {
      weak: [
        '准备自我介绍/规划各 1 分钟版',
        '协作冲突题用 STAR',
        '少说空话，改成具体压力事件',
      ],
      mid: [
        '把技术优势翻译成团队价值',
        '准备 2 个失败复盘故事',
        '岗位动机准备可验证理由',
      ],
      strong: [
        '继续用具体人事案例',
        '综合面衔接岗位匹配点',
        '适当补技术深挖保均衡',
      ],
    },
  },
  综合表现: {
    lead: {
      weak: '综合分偏低，先保证完整作答。',
      mid: '综合中等，优先补最短板维度。',
      strong: '综合较稳，交替练技术与表达。',
    },
    items: {
      weak: [
        '减少空白题，保证实质回答',
        '从雷达最低维度专项练',
        '交卷前检查可补要点',
      ],
      mid: [
        '按最短板制定本周练习清单',
        '技术面与人事面交替练习',
        '每场复盘跑题与缺证据处',
      ],
      strong: [
        '提高难度：限时与追问',
        '保持练习节奏防回落',
        '把优势维度做成标准卡片',
      ],
    },
  },
}

function buildTip(name: string, score: number) {
  const level = levelOf(score)
  const external = (props.analyses?.[name] || '').trim()
  if (external) {
    return {
      name,
      score,
      lead: `当前「${name}」得分 ${score}。`,
      items: external.split(/\n+/).map((s) => s.trim()).filter(Boolean).slice(0, 4),
    }
  }
  const pack = DIM_TIPS[name]
  if (pack) {
    return {
      name,
      score,
      lead: `${pack.lead[level]}（${score} 分）`,
      items: pack.items[level],
    }
  }
  return {
    name,
    score,
    lead: `「${name}」当前 ${score} 分。`,
    items: [
      '结合近几次面试反馈整理丢分点',
      '准备 2～3 个可复述要点与例子',
      '下一场刻意练习该维度并复盘',
    ],
  }
}

function resolveSide(i: number): 'top' | 'right' | 'bottom' | 'left' {
  const n = labels.value.length
  const a = angleOf(i, n)
  const cos = Math.cos(a)
  const sin = Math.sin(a)
  if (Math.abs(cos) >= Math.abs(sin)) return cos >= 0 ? 'right' : 'left'
  return sin >= 0 ? 'bottom' : 'top'
}

function updateAnchor() {
  const i = activeIndex.value
  const el = wrapRef.value
  if (i == null || !el || !labels.value.length) {
    anchorScreen.value = null
    return
  }
  const rect = el.getBoundingClientRect()
  // 锚在最外圈外侧，气泡贴着维度旁
  const p = pointAt(1.22, i, labels.value.length)
  const x = rect.left + ((p.x + pad) / vbSize.value) * rect.width
  const y = rect.top + ((p.y + pad) / vbSize.value) * rect.height
  anchorScreen.value = { x, y, side: resolveSide(i) }
}

const activeTip = computed(() => {
  const i = activeIndex.value
  if (i == null || !anchorScreen.value) return null
  const lab = labels.value[i]
  if (!lab) return null
  const tip = buildTip(lab.name, lab.score)
  const { x, y, side } = anchorScreen.value
  return {
    ...tip,
    side,
    style: { left: `${x}px`, top: `${y}px` },
  }
})

function setHover(i: number) {
  hoverIndex.value = i
  nextTick(updateAnchor)
}

function clearHover() {
  hoverIndex.value = null
  anchorScreen.value = null
}

function onWrapLeave() {
  window.setTimeout(() => {
    if (tipHovering.value) return
    clearHover()
  }, 80)
}

function onTipLeave() {
  tipHovering.value = false
  clearHover()
}

watch(activeIndex, () => nextTick(updateAnchor))
watch(labels, clearHover)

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
  width: min(100%, 400px);
  margin: 0 auto;
  display: flex;
  flex-direction: column;
  align-items: center;
  justify-content: center;
  min-height: 280px;
}
.radar-svg {
  width: 100%;
  height: auto;
  overflow: visible;
  display: block;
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
  fill: rgba(15, 118, 110, 0.16);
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
  fill: #334155;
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
</style>

<style>
/* Teleport 到 body，需非 scoped */
.knowledge-radar-tip {
  position: fixed;
  z-index: 4000;
  width: min(300px, calc(100vw - 24px));
  padding: 12px 14px;
  background: #fff;
  border: 1px solid #99f6e4;
  border-radius: 10px;
  box-shadow: 0 12px 32px rgba(15, 118, 110, 0.18);
  pointer-events: auto;
}
.knowledge-radar-tip.side-right {
  transform: translate(14px, -50%);
}
.knowledge-radar-tip.side-left {
  transform: translate(calc(-100% - 14px), -50%);
}
.knowledge-radar-tip.side-top {
  transform: translate(-50%, calc(-100% - 14px));
}
.knowledge-radar-tip.side-bottom {
  transform: translate(-50%, 14px);
}
.knowledge-radar-tip .tip-arrow {
  position: absolute;
  width: 10px;
  height: 10px;
  background: #fff;
  border-left: 1px solid #99f6e4;
  border-top: 1px solid #99f6e4;
}
.knowledge-radar-tip.side-right .tip-arrow {
  left: -6px;
  top: 50%;
  transform: translateY(-50%) rotate(-45deg);
}
.knowledge-radar-tip.side-left .tip-arrow {
  right: -6px;
  top: 50%;
  transform: translateY(-50%) rotate(135deg);
}
.knowledge-radar-tip.side-top .tip-arrow {
  left: 50%;
  bottom: -6px;
  transform: translateX(-50%) rotate(-135deg);
}
.knowledge-radar-tip.side-bottom .tip-arrow {
  left: 50%;
  top: -6px;
  transform: translateX(-50%) rotate(45deg);
}
.knowledge-radar-tip .tip-head {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 10px;
  margin-bottom: 6px;
}
.knowledge-radar-tip .tip-name {
  font-weight: 700;
  color: #0f766e;
  font-size: 13px;
  line-height: 1.3;
}
.knowledge-radar-tip .tip-score {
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
.knowledge-radar-tip .tip-lead {
  margin: 0 0 8px;
  color: #334155;
  font-size: 12.5px;
  line-height: 1.55;
}
.knowledge-radar-tip .tip-list {
  margin: 0;
  padding-left: 16px;
  color: #475569;
  font-size: 12px;
  line-height: 1.65;
}
.knowledge-radar-tip .tip-list li {
  margin-bottom: 2px;
}
</style>
