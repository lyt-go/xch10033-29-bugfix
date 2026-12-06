/** 工作台的记录、分页结果与操作回执。 */

export type EntryRow = {
  id: number
  status: string
  pending: boolean
  abnormal: boolean
  [field: string]: string | number | boolean
}

export type ModuleMeta = {
  key: string
  name: string
  entity: string
  desc: string
  fields: string[]
  statuses: string[]
  actions: string[]
  actionTargets: Record<string, string>
  hold?: { action: string; source: string; match_field: string; source_status: string; message: string } | null
  metrics: string[]
}

export type PageResult = {
  items: EntryRow[]
  total: number
  page: number
  size: number
}

export type ActionResult = {
  ok: boolean
  message: string
}

export type OverviewResult = {
  cards: { label: string; value: number }[]
  modules: { name: string; created: number; pending: number; abnormal: number }[]
}

/** 信息公开事项的反馈凭据视图（受理快照、回复席与核实材料）。 */
export type DisclosureFeedbackRecord = {
  反馈编号: string
  原事项编号?: string
  涉及地块?: string[]
  签发时地块范围?: string[]
  受理编号?: string
  受理组?: string
  状态?: string
  核实材料?: { 核实组?: string; 核实内容?: string; 受理编号?: string }[]
  回复?: { 回复组?: string; 受理编号?: string; 受理回执?: string; 内容?: string } | null
  是否已受理?: boolean
  是否已办结?: boolean
  回复席?: { 牵头组?: string; 可发回复组?: string[]; 可补核实组?: string[]; 说明?: string }
  受理快照?: {
    受理编号?: string
    受理地块?: string[]
    受理事项编号?: string
    受理回执?: string
  }
}

export type DisclosureFeedbackDetail = {
  事项编号: string
  公开事项: string
  关联依据: string
  地块范围: string
  关联地块范围: string[]
  牵头组?: string
  牵头组候选?: string[]
  回复席?: { 牵头组?: string; 可发回复组?: string[]; 可补核实组?: string[]; 说明?: string }
  反馈记录: DisclosureFeedbackRecord[]
  打开凭据?: DisclosureFeedbackRecord
}

export type PlotDisclosureResult = {
  plot_number: string
  plot_code: string
  items: EntryRow[]
  total: number
}
