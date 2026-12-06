import { request } from './client'
import { moduleMeta } from '@/data/modules'
import type {
  ActionResult,
  DisclosureFeedbackDetail,
  EntryRow,
  OverviewResult,
  PageResult,
  PlotDisclosureResult,
} from '@/data/types'

export { moduleMeta }

export async function listEntries(
  key: string,
  filters: Record<string, string> = {},
): Promise<PageResult> {
  const query = new URLSearchParams(filters)
  query.set('size', '200')
  const items: EntryRow[] = []
  for (let page = 1; ; page++) {
    query.set('page', String(page))
    const response = await request(`/api/${key}?${query}`)
    if (!response.ok) throw new Error('业务数据读取失败')
    const result: PageResult = await response.json()
    items.push(...result.items)
    if (!result.items.length || items.length >= result.total) {
      return { ...result, items, total: items.length }
    }
  }
}

export async function createEntry(
  key: string,
  values: Record<string, string>,
): Promise<ActionResult> {
  const response = await request(`/api/${key}`, {
    method: 'POST',
    body: JSON.stringify({ values }),
  })
  return await response.json()
}

export async function runAction(
  key: string,
  id: number,
  action: string,
  values: Record<string, unknown> = {},
): Promise<ActionResult> {
  const response = await request(`/api/${key}/${id}/actions`, {
    method: 'POST',
    body: JSON.stringify({ action, values }),
  })
  return await response.json()
}

export async function getPublicDiscloseFeedback(entryId: number): Promise<DisclosureFeedbackDetail> {
  const response = await request(`/api/public-disclose/items/${entryId}/feedback`)
  if (!response.ok) throw new Error('公开事项反馈详情读取失败')
  return await response.json()
}

export async function getPublicDiscloseFeedbackByReceipt(
  receiptNumber: string,
): Promise<DisclosureFeedbackDetail> {
  const response = await request(
    `/api/public-disclose/receipts/${encodeURIComponent(receiptNumber)}`,
  )
  if (!response.ok) throw new Error(`反馈编号 ${receiptNumber} 不存在或已归档`)
  return await response.json()
}

export async function publicDisclosuresForPlot(plotNumber: string): Promise<PlotDisclosureResult> {
  const response = await request(
    `/api/cross-link/public-disclose?plot_number=${encodeURIComponent(plotNumber)}`,
  )
  if (!response.ok) throw new Error('公开事项地块查询失败')
  return await response.json()
}

export async function downloadEntries(
  key: string,
  filters: Record<string, string> = {},
): Promise<void> {
  const query = new URLSearchParams(filters).toString()
  const response = await request(`/api/${key}/export?${query}`)
  if (!response.ok) throw new Error('业务数据导出失败')
  const url = URL.createObjectURL(await response.blob())
  const anchor = document.createElement('a')
  anchor.href = url
  anchor.download = `${key}.csv`
  document.body.appendChild(anchor)
  anchor.click()
  document.body.removeChild(anchor)
  URL.revokeObjectURL(url)
}

export async function loadOverview(): Promise<OverviewResult> {
  const response = await request('/api/overview')
  if (!response.ok) throw new Error('运营概览读取失败')
  return await response.json()
}
