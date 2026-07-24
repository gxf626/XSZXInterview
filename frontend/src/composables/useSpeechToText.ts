import { onUnmounted, ref } from 'vue'

type SpeechRecognitionLike = {
  lang: string
  continuous: boolean
  interimResults: boolean
  maxAlternatives: number
  start: () => void
  stop: () => void
  abort: () => void
  onstart: ((ev: Event) => void) | null
  onend: ((ev: Event) => void) | null
  onerror: ((ev: any) => void) | null
  onresult: ((ev: any) => void) | null
}

function getSpeechRecognitionCtor(): (new () => SpeechRecognitionLike) | null {
  const w = window as any
  return w.SpeechRecognition || w.webkitSpeechRecognition || null
}

function isSecureForMic() {
  // localhost / 127.0.0.1 / https 才允许麦克风
  return window.isSecureContext === true
}

export function useSpeechToText(options?: {
  lang?: string
  onFinal?: (text: string) => void
}) {
  const supported = !!getSpeechRecognitionCtor()
  const secureContext = isSecureForMic()
  const listening = ref(false)
  const interimText = ref('')
  const errorText = ref('')
  let recognition: SpeechRecognitionLike | null = null
  let wantListening = false

  function ensureRecognition() {
    if (recognition) return recognition
    const Ctor = getSpeechRecognitionCtor()
    if (!Ctor) return null
    const r = new Ctor()
    r.lang = options?.lang || 'zh-CN'
    r.continuous = true
    r.interimResults = true
    r.maxAlternatives = 3
    r.onstart = () => {
      listening.value = true
      errorText.value = ''
    }
    r.onend = () => {
      listening.value = false
      interimText.value = ''
      // Chrome 会在一段时间后自动结束；若用户仍希望录音则重启
      if (wantListening) {
        try {
          r.start()
        } catch {
          wantListening = false
        }
      }
    }
    r.onerror = (ev: any) => {
      const code = ev?.error || 'unknown'
      if (code === 'aborted' || code === 'no-speech') return
      if (code === 'not-allowed') {
        errorText.value = '未获得麦克风权限，请在浏览器中允许后重试'
      } else if (code === 'network') {
        errorText.value = '语音识别需要网络连接（浏览器云端识别）'
      } else {
        errorText.value = `语音识别异常：${code}`
      }
      wantListening = false
      listening.value = false
    }
    r.onresult = (event: any) => {
      let interim = ''
      const finals: string[] = []
      for (let i = event.resultIndex; i < event.results.length; i++) {
        const result = event.results[i]
        // 在多个候选中取置信度最高的
        let best = result[0]
        for (let j = 1; j < result.length; j++) {
          const alt = result[j]
          if ((alt?.confidence ?? 0) > (best?.confidence ?? 0)) best = alt
        }
        const transcript = String(best?.transcript || '').trim()
        if (!transcript) continue
        if (result.isFinal) finals.push(transcript)
        else interim += transcript
      }
      interimText.value = interim
      if (finals.length) {
        const chunk = finals.join('')
        options?.onFinal?.(chunk)
      }
    }
    recognition = r
    return r
  }

  function start() {
    errorText.value = ''
    interimText.value = ''
    if (!isSecureForMic()) {
      errorText.value =
        '当前为非安全页面（http://局域网IP），浏览器禁止麦克风。请改用 https:// 地址，或本机用 http://localhost:5173'
      return false
    }
    const r = ensureRecognition()
    if (!r) {
      errorText.value = '当前浏览器不支持语音识别，请使用 Chrome / Edge'
      return false
    }
    wantListening = true
    try {
      r.start()
      return true
    } catch (e: any) {
      // InvalidStateError: already started
      if (String(e?.name || e).includes('InvalidStateError')) return true
      errorText.value = e?.message || '无法启动语音识别'
      wantListening = false
      return false
    }
  }

  function stop() {
    wantListening = false
    interimText.value = ''
    try {
      recognition?.stop()
    } catch {
      // ignore
    }
    listening.value = false
  }

  function abort() {
    wantListening = false
    interimText.value = ''
    try {
      recognition?.abort()
    } catch {
      // ignore
    }
    listening.value = false
  }

  onUnmounted(() => abort())

  return {
    supported,
    secureContext,
    listening,
    interimText,
    errorText,
    start,
    stop,
    abort,
  }
}
