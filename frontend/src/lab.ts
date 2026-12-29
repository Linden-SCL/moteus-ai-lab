export interface Plan { target_deg: number; natural_hz: number; damping: number }
export interface Summary {
  id: string
  created_utc: string
  parameters: Plan
  metrics: {
    overshoot_pct: number
    rise_ms: number | null
    settling_ms: number | null
    end_error_deg: number
  }
}
export interface Run extends Summary { time_ms: number[]; position_deg: number[] }
export interface Search { count: number; feasible: number; best: Run | null }
export const defaults: Plan = { target_deg: 10, natural_hz: 5, damping: 0.5 }
export const controls = [
  { key: 'target_deg', label: '目标位置', unit: '°', min: 1, max: 90, step: 1 },
  { key: 'natural_hz', label: '固有频率', unit: 'Hz', min: 1, max: 30, step: 0.5 },
  { key: 'damping', label: '阻尼比', unit: 'ζ', min: 0.05, max: 2, step: 0.01 },
] as const

export async function request<T>(path: string, body?: object, signal?: AbortSignal): Promise<T> {
  const response = await fetch('/api/' + path, {
    signal,
    ...(body && { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(body) }),
  })
  if (!response.ok) {
    const info = await response.json().catch(() => ({}))
    throw new Error(typeof info.detail === 'string' ? info.detail :
      response.status === 422 ? '请检查输入范围' : '请求失败 ' + response.status)
  }
  return response.json()
}

export function describe(p: Plan) {
  return p.target_deg + '°  /  ' + p.natural_hz + ' Hz  /  ζ ' + p.damping
}

export function download(run: Run) {
  const lines = ['source,run_id,time_ms,target_deg,position_deg']
  run.time_ms.forEach((t, i) => lines.push(['demo', run.id, t, run.parameters.target_deg, run.position_deg[i]].join(',')))
  const link = document.createElement('a')
  link.href = URL.createObjectURL(new Blob([lines.join('\r\n')], { type: 'text/csv' }))
  link.download = 'demo-' + run.id + '.csv'
  link.click()
  setTimeout(() => URL.revokeObjectURL(link.href), 2000)
}
