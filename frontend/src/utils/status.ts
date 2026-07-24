/** 面试场次状态 */
export const SESSION_STATUS_MAP: Record<string, string> = {
  generating: '出题中',
  generate_failed: '出题失败',
  ready: '待开始',
  in_progress: '进行中',
  scoring: '评分中',
  completed: '已完成',
  timeout: '已超时交卷',
  abandoned: '已放弃',
}

/** 报告状态 */
export const REPORT_STATUS_MAP: Record<string, string> = {
  scoring: '评分中',
  completed: '已完成',
  failed: '评分失败',
}

/** 面试类型 */
export const INTERVIEW_TYPE_MAP: Record<string, string> = {
  tech: '技术面',
  hr: '人事面',
  mixed: '综合面',
}

/** 练习/考核模式 */
export const EXAM_MODE_MAP: Record<string, string> = {
  practice: '练习',
  exam: '考核',
}

export function sessionStatusText(status?: string | null): string {
  if (!status) return '—'
  return SESSION_STATUS_MAP[status] || status
}

export function reportStatusText(status?: string | null): string {
  if (!status) return '—'
  return REPORT_STATUS_MAP[status] || status
}

export function interviewTypeText(type?: string | null): string {
  if (!type) return '—'
  return INTERVIEW_TYPE_MAP[type] || type
}

export function examModeText(mode?: string | null): string {
  if (!mode) return '—'
  return EXAM_MODE_MAP[mode] || mode
}
