<template>
  <section class="analytics" :class="{ 'no-top-border': noTopBorder }" v-loading="loading">
    <div class="analytics-head">
      <h3>{{ title }}</h3>
      <p class="hint">{{ hint }}</p>
    </div>

    <div class="stat-row">
      <div v-for="item in summaryCards" :key="item.label" class="stat" :class="item.tone">
        <div class="stat-icon">
          <el-icon :size="20"><component :is="item.icon" /></el-icon>
        </div>
        <div class="stat-body">
          <div class="stat-num">{{ item.value }}</div>
          <div class="stat-label">{{ item.label }}</div>
        </div>
      </div>
    </div>

    <div class="chart-card chart-full">
      <div class="chart-title">最近面试成绩趋势</div>
      <ScoreTrendLineChart :data="scoreTrend" :height="260" />
    </div>

    <div class="mid-grid">
      <div class="chart-card">
        <div class="chart-title">能力维度掌握</div>
        <KnowledgeRadarChart :scores="knowledgeRadar" :size="330" />
      </div>
      <div class="chart-card type-gap-card">
        <div class="chart-title">技术题 / 人事题差距</div>
        <p class="card-desc">比较两类题目的平均得分，找出偏科方向</p>

        <div class="h-bars">
          <div class="h-row">
            <div class="h-meta">
              <span class="h-name tech">技术题</span>
              <span class="h-count">{{ typeScores.tech_count || 0 }} 题</span>
            </div>
            <div class="h-track">
              <div class="h-fill tech" :style="{ width: barWidth(typeScores.tech) }" />
            </div>
            <div class="h-score tech">{{ fmtScore(typeScores.tech) }}</div>
          </div>
          <div class="h-row">
            <div class="h-meta">
              <span class="h-name hr">人事题</span>
              <span class="h-count">{{ typeScores.hr_count || 0 }} 题</span>
            </div>
            <div class="h-track">
              <div class="h-fill hr" :style="{ width: barWidth(typeScores.hr) }" />
            </div>
            <div class="h-score hr">{{ fmtScore(typeScores.hr) }}</div>
          </div>
        </div>

        <div class="gap-box">
          <div class="gap-head">
            <span v-if="typeScores.gap != null">分差 {{ typeScores.gap }}</span>
            <span v-else>分差 —</span>
            <em v-if="strongerLabel" :class="typeScores.stronger || ''">{{ strongerLabel }}</em>
          </div>
          <p>{{ typeScores.hint || '暂无对比数据' }}</p>
        </div>

        <div class="balance-block">
          <div class="balance-labels">
            <span class="tech">技术侧</span>
            <span>偏科天平</span>
            <span class="hr">人事侧</span>
          </div>
          <div class="balance-track">
            <div class="balance-mid" />
            <div class="balance-knob" :style="{ left: balanceKnobLeft }" />
          </div>
          <p class="balance-hint">{{ balanceHint }}</p>
        </div>

        <div class="share-block">
          <div class="share-title">近期作答题量占比</div>
          <div class="share-bar">
            <div
              class="share-seg tech"
              :style="{ flex: `0 0 ${typeShare.tech}%` }"
              :title="`技术题 ${typeScores.tech_count || 0}`"
            />
            <div
              class="share-seg hr"
              :style="{ flex: `0 0 ${typeShare.hr}%` }"
              :title="`人事题 ${typeScores.hr_count || 0}`"
            />
          </div>
          <div class="share-legend">
            <span><i class="dot tech" />技术 {{ typeShare.tech }}%</span>
            <span><i class="dot hr" />人事 {{ typeShare.hr }}%</span>
          </div>
        </div>
      </div>
    </div>

    <div class="chart-card chart-full">
      <div class="chart-title">完成率 / 超时 / 中途退出</div>
      <p class="card-desc">
        近期已开始作答共 {{ completion.started }} 场，三类最终结果互斥展示
      </p>
      <div class="completion-row" v-if="completion.started">
        <div class="comp-stat">
          <div class="comp-num">{{ fmtRate(completion.completion_rate) }}</div>
          <div class="comp-label">正常完成</div>
          <div class="comp-sub">{{ completion.normal_completed }} 场</div>
        </div>
        <div class="comp-stat warn">
          <div class="comp-num">{{ fmtRate(completion.timeout_rate) }}</div>
          <div class="comp-label">超时</div>
          <div class="comp-sub">{{ completion.timeout }} 场</div>
        </div>
        <div class="comp-stat danger">
          <div class="comp-num">{{ fmtRate(completion.early_exit_rate) }}</div>
          <div class="comp-label">考核中途退出</div>
          <div class="comp-sub">{{ completion.early_exit }} 场</div>
        </div>
      </div>
      <div class="stack-bar" v-if="completion.started && stackSegments.length">
        <div
          v-for="seg in stackSegments"
          :key="seg.key"
          class="seg"
          :class="seg.key"
          :style="{ flex: `0 0 ${seg.percent}%` }"
          :title="`${seg.label} ${seg.count} 场（${seg.percent}%）`"
        />
      </div>
      <div v-if="completion.started" class="stack-legend">
        <span v-for="seg in stackLegend" :key="seg.key">
          <i class="dot" :class="seg.key" />{{ seg.label }}
          <em>{{ seg.count }}场 · {{ seg.percent }}%</em>
        </span>
      </div>
      <el-empty v-else description="暂无进入作答的面试场次" :image-size="56" />
    </div>
  </section>
</template>

<script setup lang="ts">
import { computed, onMounted, reactive, ref } from 'vue'
import { ElMessage } from 'element-plus'
import { DataAnalysis, Histogram, Medal, Timer } from '@element-plus/icons-vue'
import ScoreTrendLineChart from '@/components/ScoreTrendLineChart.vue'
import KnowledgeRadarChart from '@/components/KnowledgeRadarChart.vue'

const props = withDefaults(
  defineProps<{
    /** 返回接口响应（含 data）或直接返回分析对象 */
    loader: () => Promise<any>
    title?: string
    hint?: string
    noTopBorder?: boolean
  }>(),
  {
    title: '面试数据分析',
    hint: '基于近期面试记录，展示成绩变化、题型差距与作答纪律',
    noTopBorder: false,
  },
)

const loading = ref(false)
const summary = reactive({
  total_sessions: 0,
  scored_sessions: 0,
  avg_score: null as number | null,
  best_score: null as number | null,
  latest_score: null as number | null,
})
const scoreTrend = ref<any[]>([])
const knowledgeRadar = ref<Record<string, number>>({})
const typeScores = reactive({
  tech: null as number | null,
  hr: null as number | null,
  tech_count: 0,
  hr_count: 0,
  gap: null as number | null,
  stronger: null as string | null,
  hint: '',
})
const completion = reactive({
  started: 0,
  normal_completed: 0,
  timeout: 0,
  early_exit: 0,
  unfinished: 0,
  completion_rate: null as number | null,
  timeout_rate: null as number | null,
  early_exit_rate: null as number | null,
})

const outcomeDefs = [
  { key: 'ok', label: '正常完成', countKey: 'normal_completed' as const },
  { key: 'timeout', label: '超时', countKey: 'timeout' as const },
  { key: 'exit', label: '考核中途退出', countKey: 'early_exit' as const },
]

const stackLegend = computed(() => {
  const started = completion.started || 0
  const settled =
    (completion.normal_completed + completion.timeout + completion.early_exit) || started
  return outcomeDefs.map((d) => {
    const count = Number(completion[d.countKey] || 0)
    const percent = settled ? Math.round((count * 1000) / settled) / 10 : 0
    return { key: d.key, label: d.label, count, percent }
  })
})

const stackSegments = computed(() => stackLegend.value.filter((s) => s.count > 0))

const summaryCards = computed(() => [
  {
    label: '已评分场次',
    value: String(summary.scored_sessions ?? 0),
    icon: DataAnalysis,
    tone: 'tone-a',
  },
  {
    label: '平均分',
    value: fmtScore(summary.avg_score),
    icon: Histogram,
    tone: 'tone-b',
  },
  {
    label: '最高分',
    value: fmtScore(summary.best_score),
    icon: Medal,
    tone: 'tone-c',
  },
  {
    label: '最近一场',
    value: fmtScore(summary.latest_score),
    icon: Timer,
    tone: 'tone-d',
  },
])

function fmtScore(v: number | null | undefined) {
  return v == null ? '—' : String(v)
}
function fmtRate(v: number | null | undefined) {
  return v == null ? '—' : `${v}%`
}
function barWidth(score: number | null | undefined) {
  if (score == null) return '0%'
  const peak = Math.max(Number(typeScores.tech) || 0, Number(typeScores.hr) || 0, 1)
  return `${Math.max(0, Math.min(100, (Number(score) / peak) * 100))}%`
}

const balanceKnobLeft = computed(() => {
  const t = typeScores.tech
  const h = typeScores.hr
  if (t == null && h == null) return '50%'
  const tv = Number(t) || 0
  const hv = Number(h) || 0
  const sum = tv + hv
  if (sum <= 0) return '50%'
  const pct = (hv / sum) * 100
  return `${Math.max(8, Math.min(92, pct))}%`
})

const balanceHint = computed(() => {
  const s = typeScores.stronger
  if (s === 'tech') return '当前更偏技术优势，天平靠左'
  if (s === 'hr') return '当前更偏人事优势，天平靠右'
  if (s === 'balanced') return '两侧接近，天平居中'
  return '样本不足时天平参考意义有限'
})

const strongerLabel = computed(() => {
  const s = typeScores.stronger
  if (s === 'tech') return '技术更强'
  if (s === 'hr') return '人事更强'
  if (s === 'balanced') return '较均衡'
  return ''
})

const typeShare = computed(() => {
  const tc = Number(typeScores.tech_count) || 0
  const hc = Number(typeScores.hr_count) || 0
  const total = tc + hc
  if (!total) return { tech: 50, hr: 50 }
  const tech = Math.round((tc * 1000) / total) / 10
  return { tech, hr: Math.round((100 - tech) * 10) / 10 }
})

function applyData(raw: any) {
  const data = raw?.data ?? raw ?? {}
  Object.assign(summary, {
    total_sessions: 0,
    scored_sessions: 0,
    avg_score: null,
    best_score: null,
    latest_score: null,
    ...(data.summary || {}),
  })
  scoreTrend.value = data.score_trend || []
  knowledgeRadar.value = data.knowledge_radar || {}
  Object.assign(typeScores, {
    tech: null,
    hr: null,
    tech_count: 0,
    hr_count: 0,
    gap: null,
    stronger: null,
    hint: '',
    ...(data.type_scores || {}),
  })
  Object.assign(completion, {
    started: 0,
    normal_completed: 0,
    timeout: 0,
    early_exit: 0,
    unfinished: 0,
    completion_rate: null,
    timeout_rate: null,
    early_exit_rate: null,
    ...(data.completion || {}),
  })
}

async function reload() {
  loading.value = true
  try {
    const res = await props.loader()
    applyData(res)
  } catch (e: any) {
    ElMessage.error(e.message || '加载面试分析失败')
  } finally {
    loading.value = false
  }
}

onMounted(reload)

defineExpose({ reload })
</script>

<style scoped>
.analytics {
  margin-top: 28px;
  padding-top: 22px;
  border-top: 1px solid #e5e7eb;
}
.analytics.no-top-border {
  margin-top: 0;
  padding-top: 0;
  border-top: none;
}
.analytics-head h3 {
  margin: 0 0 4px;
  font-size: 17px;
  color: #111827;
}
.hint {
  margin: 0 0 16px;
  color: #6b7280;
  font-size: 13px;
}
.stat-row {
  display: grid;
  grid-template-columns: repeat(4, minmax(0, 1fr));
  gap: 12px;
  margin-bottom: 16px;
}
.stat {
  display: flex;
  align-items: center;
  gap: 12px;
  border-radius: 12px;
  padding: 14px 16px;
  border: 1px solid #e5e7eb;
  background: #fff;
}
.stat-icon {
  width: 40px;
  height: 40px;
  border-radius: 10px;
  display: flex;
  align-items: center;
  justify-content: center;
  flex-shrink: 0;
}
.stat-body { min-width: 0; }
.stat-num {
  font-size: 22px;
  font-weight: 700;
  line-height: 1.2;
  color: #111827;
}
.stat-label {
  margin-top: 2px;
  font-size: 12px;
  color: #6b7280;
}
.tone-a .stat-icon { background: #e6f4f1; color: #0f766e; }
.tone-a .stat-num { color: #0f766e; }
.tone-b .stat-icon { background: #e8f1f8; color: #1d4f91; }
.tone-b .stat-num { color: #1d4f91; }
.tone-c .stat-icon { background: #f3eee6; color: #9a6700; }
.tone-c .stat-num { color: #9a6700; }
.tone-d .stat-icon { background: #eef0f4; color: #475569; }
.tone-d .stat-num { color: #334155; }

.chart-card {
  background: #fff;
  border: 1px solid #e8ecf1;
  border-radius: 12px;
  padding: 16px 18px 14px;
  margin-bottom: 16px;
}
.chart-full { margin-bottom: 16px; }
.mid-grid {
  display: grid;
  grid-template-columns: 1fr 1fr;
  gap: 16px;
  margin-bottom: 16px;
  align-items: stretch;
}
.mid-grid .chart-card { margin-bottom: 0; }
.type-gap-card {
  display: flex;
  flex-direction: column;
  min-height: 100%;
}
.chart-title {
  font-size: 14px;
  font-weight: 600;
  color: #1f2937;
  margin-bottom: 4px;
}
.card-desc {
  margin: 0 0 12px;
  font-size: 12px;
  color: #94a3b8;
}

.h-bars {
  display: flex;
  flex-direction: column;
  gap: 14px;
  margin: 4px 0;
  padding: 12px 14px;
  background: #f8fafc;
  border: 1px solid #eef2f7;
  border-radius: 10px;
}
.h-row {
  display: grid;
  grid-template-columns: 72px 1fr 44px;
  gap: 10px;
  align-items: center;
}
.h-meta {
  display: flex;
  flex-direction: column;
  gap: 2px;
  min-width: 0;
}
.h-name {
  font-size: 13px;
  font-weight: 600;
  color: #334155;
}
.h-name.tech { color: #0f766e; }
.h-name.hr { color: #1d4f91; }
.h-count {
  font-size: 11px;
  color: #94a3b8;
}
.h-track {
  height: 12px;
  background: #e2e8f0;
  border-radius: 999px;
  overflow: hidden;
}
.h-fill {
  height: 100%;
  border-radius: 999px;
  transition: width 0.3s ease;
  min-width: 4px;
}
.h-fill.tech { background: linear-gradient(90deg, #14b8a6, #0f766e); }
.h-fill.hr { background: linear-gradient(90deg, #60a5fa, #1d4f91); }
.h-score {
  font-size: 18px;
  font-weight: 700;
  text-align: right;
  line-height: 1;
}
.h-score.tech { color: #0f766e; }
.h-score.hr { color: #1d4f91; }

.balance-block {
  margin-top: 12px;
  padding: 10px 12px;
  background: #f8fafc;
  border-radius: 8px;
  border: 1px solid #eef2f7;
}
.balance-labels {
  display: flex;
  justify-content: space-between;
  font-size: 11px;
  color: #94a3b8;
  margin-bottom: 8px;
}
.balance-labels .tech { color: #0f766e; font-weight: 600; }
.balance-labels .hr { color: #1d4f91; font-weight: 600; }
.balance-track {
  position: relative;
  height: 8px;
  border-radius: 999px;
  background: linear-gradient(90deg, #99f6e4 0%, #e2e8f0 50%, #93c5fd 100%);
}
.balance-mid {
  position: absolute;
  left: 50%;
  top: -3px;
  width: 2px;
  height: 14px;
  background: #cbd5e1;
  transform: translateX(-50%);
}
.balance-knob {
  position: absolute;
  top: 50%;
  width: 14px;
  height: 14px;
  border-radius: 50%;
  background: #fff;
  border: 2px solid #0f766e;
  box-shadow: 0 1px 3px rgba(15, 23, 42, 0.15);
  transform: translate(-50%, -50%);
  transition: left 0.25s ease;
}
.balance-hint {
  margin: 8px 0 0;
  font-size: 12px;
  color: #64748b;
  line-height: 1.4;
}

.share-block { margin-top: 12px; }
.share-title {
  font-size: 12px;
  color: #64748b;
  margin-bottom: 6px;
}
.share-bar {
  display: flex;
  height: 10px;
  border-radius: 999px;
  overflow: hidden;
  background: #e2e8f0;
}
.share-seg.tech { background: #0f766e; }
.share-seg.hr { background: #1d4f91; }
.share-legend {
  display: flex;
  gap: 16px;
  margin-top: 6px;
  font-size: 12px;
  color: #475569;
}
.share-legend .dot {
  display: inline-block;
  width: 8px;
  height: 8px;
  border-radius: 50%;
  margin-right: 6px;
  vertical-align: middle;
}
.share-legend .dot.tech { background: #0f766e; }
.share-legend .dot.hr { background: #1d4f91; }

.gap-box {
  margin-top: 12px;
  padding: 10px 12px;
  background: #f0fdfa;
  border: 1px solid #ccfbf1;
  border-radius: 8px;
  font-size: 13px;
  color: #334155;
}
.gap-head {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 8px;
}
.gap-box span {
  font-weight: 700;
  color: #0f766e;
}
.gap-head em {
  font-style: normal;
  font-size: 12px;
  font-weight: 600;
  padding: 2px 8px;
  border-radius: 999px;
  background: #e2e8f0;
  color: #475569;
}
.gap-head em.tech {
  background: #ccfbf1;
  color: #0f766e;
}
.gap-head em.hr {
  background: #dbeafe;
  color: #1d4f91;
}
.gap-head em.balanced {
  background: #e2e8f0;
  color: #475569;
}
.gap-box p {
  margin: 6px 0 0;
  color: #64748b;
  line-height: 1.5;
}

.completion-row {
  display: grid;
  grid-template-columns: repeat(3, minmax(0, 1fr));
  gap: 12px;
  margin-bottom: 14px;
}
.comp-stat {
  text-align: center;
  padding: 14px 10px;
  background: #f0fdfa;
  border: 1px solid #ccfbf1;
  border-radius: 10px;
}
.comp-stat.warn {
  background: #fffbeb;
  border-color: #fde68a;
}
.comp-stat.danger {
  background: #fef2f2;
  border-color: #fecaca;
}
.comp-num {
  font-size: 24px;
  font-weight: 700;
  color: #0f766e;
}
.comp-stat.warn .comp-num { color: #b45309; }
.comp-stat.danger .comp-num { color: #b91c1c; }
.comp-label {
  margin-top: 2px;
  font-size: 13px;
  font-weight: 600;
  color: #334155;
}
.comp-sub {
  margin-top: 2px;
  font-size: 12px;
  color: #94a3b8;
}
.stack-bar {
  display: flex;
  width: 100%;
  height: 14px;
  border-radius: 999px;
  overflow: hidden;
  background: #e2e8f0;
}
.seg {
  height: 100%;
  min-width: 0;
}
.seg.ok { background: #0f766e; }
.seg.timeout { background: #d97706; }
.seg.exit { background: #dc2626; }
.stack-legend {
  display: flex;
  flex-wrap: wrap;
  gap: 16px;
  margin-top: 10px;
  font-size: 12px;
  color: #475569;
}
.stack-legend .dot {
  display: inline-block;
  width: 8px;
  height: 8px;
  border-radius: 50%;
  margin-right: 4px;
}
.stack-legend em {
  margin-left: 4px;
  font-style: normal;
  color: #94a3b8;
}
.dot.ok { background: #0f766e; }
.dot.timeout { background: #d97706; }
.dot.exit { background: #dc2626; }

@media (max-width: 900px) {
  .stat-row { grid-template-columns: repeat(2, minmax(0, 1fr)); }
  .mid-grid, .completion-row { grid-template-columns: 1fr; }
}
</style>
