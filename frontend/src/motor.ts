export interface MotorPlan {
  target_deg: number
  kp: number
  kd: number
  inertia: number
  load_nm: number
}
export interface MotorSummary {
  id: string
  created_utc: string
  parameters: MotorPlan
  metrics: { overshoot_pct:number; peak_iq:number; peak_rpm:number; deviation_deg:number; mae_deg:number }
}
export interface MotorRun extends MotorSummary {
  position_deg: number[]
  encoder_deg: number[]
  rpm: number[]
  iq_a: number[]
  id_a: number[]
  torque_nm: number[]
}

const standard = { target_deg:15, kp:4, kd:0.05, inertia:1, load_nm:0.06 }
export const presets = [
  { name:'空载', plan:{...standard,load_nm:0} },
  { name:'突加负载', plan:standard },
  { name:'大惯量', plan:{...standard,inertia:6} }
]
export const fields = [
  {key:'target_deg', label:'目标位置', min:1, max:90, step:1, unit:'°'},
  {key:'kp', label:'位置增益 Kp', min:0.5, max:16, step:0.1, unit:''},
  {key:'kd', label:'微分增益 Kd', min:0.005, max:0.3, step:0.005, unit:''},
  {key:'inertia', label:'转动惯量', min:1, max:10, step:0.1, unit:'×'},
  {key:'load_nm', label:'反向负载', min:0, max:0.2, step:0.005, unit:'N·m'}
] as const
export const measures = [
  {key:'overshoot_pct', label:'初始超调', icon:'peak', digits:2, unit:'%'},
  {key:'peak_rpm', label:'峰值转速', icon:'rise', digits:1, unit:'rpm'},
  {key:'peak_iq', label:'峰值 Iq', icon:'scope', digits:2, unit:'A'},
  {key:'deviation_deg', label:'窗口偏差', icon:'target', digits:2, unit:'°'}
] as const
export const csvUrl = (id:string) => '/api/motor/runs/'+id+'/samples.csv'
export const describeMotor = (p:MotorPlan) =>
  p.target_deg+'° · Kp '+p.kp+' · Kd '+p.kd+' · '+p.inertia+'× 惯量 · '+p.load_nm+' N·m'
