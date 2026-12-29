export type Axis = 'd' | 'q'
export type Rotor = 'locked' | 'free'
export type Plan = { axis:Axis; rotor:Rotor; target_a:number; bandwidth_hz:number }
export type Metrics = {
  rise_ms:number|null; overshoot_pct:number; settling_ms:number|null; tail_error_a:number
}
export type Summary = {id:string; created_utc:string; parameters:Plan; metrics:Metrics}
export type Run = Summary & {
  time_ms:number[]; ref_a:number[]; id_a:number[]; iq_a:number[]
  vd_v:number[]; vq_v:number[]; rpm:number[]; torque_nm:number[]
  ia_a:number[]; ib_a:number[]; ic_a:number[]
}
export type Scan = {bandwidth_hz:number; metrics:Metrics|null}
export const initial:Plan = {axis:'q',rotor:'locked',target_a:4,bandwidth_hz:400}
export const rotorName = (v:Rotor) => v==='locked'?'锁定转子':'自由转动'
export const describe = (p:Plan) =>
  'I'+p.axis+' '+p.target_a+' A · '+p.bandwidth_hz+' Hz · '+rotorName(p.rotor)
export const csv = (id:string) => '/api/current/runs/'+id+'/samples.csv'
export const measures = [
  {key:'rise_ms', label:'上升时间', unit:'ms', icon:'rise', empty:'未达到', digits:3},
  {key:'overshoot_pct', label:'超调量', unit:'%', icon:'peak', empty:'—', digits:2},
  {key:'settling_ms', label:'调节时间', unit:'ms', icon:'clock', empty:'未稳定', digits:3},
  {key:'tail_error_a', label:'末段误差', unit:'A', icon:'target', empty:'—', digits:4},
] as const

export function exportSweep(scan:Scan[], plan:Plan) {
  const rows = ['source,axis,rotor,target_a,bandwidth_hz,rise_ms,overshoot_pct,settling_ms,tail_error_a,status']
  for (const {bandwidth_hz,metrics:m} of scan) {
    rows.push(['firmware_sim',plan.axis,plan.rotor,plan.target_a,bandwidth_hz,
      m?.rise_ms,m?.overshoot_pct,m?.settling_ms,m?.tail_error_a,
      !m?'fault':m.settling_ms===null?'unsettled':'settled'].join(','))
  }
  const a=document.createElement('a')
  a.href=URL.createObjectURL(new Blob([rows.join('\r\n')],{type:'text/csv'}))
  a.download='current-sweep-'+plan.axis+'-'+plan.rotor+'.csv'
  a.click()
  setTimeout(()=>URL.revokeObjectURL(a.href),2000)
}
