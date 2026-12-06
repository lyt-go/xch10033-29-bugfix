<template>
  <section class="page" :data-module="meta.key">
    <header class="page-head">
      <div>
        <h2>{{ meta.name }}</h2>
        <p class="page-desc">{{ meta.desc }}</p>
      </div>
      <div class="page-actions">
        <button class="btn primary" data-testid="open-create" type="button" @click="openCreate">
          登记{{ meta.entity }}
        </button>
        <button class="btn" data-testid="export" type="button" @click="exportRows">
          导出{{ meta.name }}清单
        </button>
      </div>
    </header>

    <div class="stat-row">
      <article v-for="item in stats" :key="item.label" class="stat-card">
        <span class="stat-label">{{ item.label }}</span>
        <strong class="stat-value">{{ item.value }}</strong>
      </article>
    </div>

    <p class="status-legend">
      <span v-for="item in statusSummary" :key="item.status" class="legend-item">
        {{ item.status }}：{{ item.count }}
      </span>
    </p>

    <form class="filter-bar" @submit.prevent="reload">
      <label v-for="field in filterFields" :key="field" class="filter-item">
        <span>{{ field }}</span>
        <input v-model="filters[field]" :data-testid="`filter-${field}`" :placeholder="`按${field}检索`" />
      </label>
      <button class="btn" data-testid="query" type="submit">查询</button>
      <button class="btn ghost" data-testid="reset" type="button" @click="resetFilters">重置条件</button>
    </form>

    <div class="table-scroll"><table class="data-table">
      <thead>
        <tr>
          <th v-for="column in meta.fields" :key="column">{{ column }}</th>
          <th>当前状态</th>
          <th>可执行动作</th>
        </tr>
      </thead>
      <tbody>
        <tr v-for="row in rows" :key="String(row.id)" :data-testid="`row-${row.id}`" :data-status="String(row.status)">
          <td v-for="column in meta.fields" :key="column">{{ row[column] ?? '—' }}</td>
          <td>{{ row.status }}</td>
          <td class="row-actions">
            <button
              v-for="action in meta.actions"
              :key="action"
              class="link"
              type="button"
              :data-testid="`action-${row.id}-${action}`"
              @click="runAction(action, row)"
            >
              {{ action }}
            </button>
            <button
              v-if="meta.key === 'public_disclose'"
              class="link"
              type="button"
              :data-testid="`detail-${row.id}`"
              @click="openFeedback(row)"
            >
              反馈受理
            </button>
          </td>
        </tr>
        <tr v-if="!rows.length">
          <td :colspan="meta.fields.length + 2" class="empty-state">
            暂无{{ meta.name }}数据，可先登记{{ meta.entity }}
          </td>
        </tr>
      </tbody>
    </table></div>

    <div v-if="showCreate" class="modal-backdrop" data-testid="create-modal">
      <form class="modal" @submit.prevent="submitCreate">
        <h3>登记{{ meta.entity }}</h3>
        <label v-for="field in meta.fields" :key="field" class="create-field">
          <span>{{ field }}</span>
          <input v-model="createValues[field]" :data-testid="`create-${field}`" :required="meta.fields.slice(0, 3).includes(field)" />
        </label>
        <div class="page-actions">
          <button class="btn" type="button" @click="showCreate = false">取消</button>
          <button class="btn primary" data-testid="submit-create" type="submit" :disabled="creating">
            {{ creating ? '提交中…' : '确认登记' }}
          </button>
        </div>
      </form>
    </div>

    <footer class="page-foot">
      <span>共 {{ total }} 条{{ meta.name }}记录</span>
      <span v-if="errorMessage" class="error-text">{{ errorMessage }}</span>
    </footer>

    <div v-if="meta.key === 'public_disclose'" class="feedback-panel" data-testid="feedback-panel">
      <h3>公开事项反馈受理</h3>
      <form class="filter-bar" @submit.prevent="lookupReceipt">
        <label class="filter-item">
          <span>原反馈编号</span>
          <input v-model="receiptNumber" data-testid="receipt-number" placeholder="如 FB-2026-0001" />
        </label>
        <button class="btn" data-testid="open-by-receipt" type="submit">从原号打开事项</button>
      </form>
      <p v-if="feedbackError" class="error-text" data-testid="feedback-error">{{ feedbackError }}</p>
      <div v-if="feedbackDetail" class="feedback-detail" data-testid="feedback-detail">
        <h4>
          {{ feedbackDetail.事项编号 }} · {{ feedbackDetail.公开事项 }}
          <small>（{{ feedbackDetail.地块范围 }}）</small>
        </h4>
        <p class="feedback-basis">关联依据：{{ feedbackDetail.关联依据 }}</p>
        <p class="feedback-seat">
          牵头组：{{ feedbackDetail.牵头组 || '尚未选定' }}；
          可发回复组：{{ feedbackDetail.回复席?.可发回复组?.join('、') || '无' }}；
          可补核实组：{{ feedbackDetail.回复席?.可补核实组?.join('、') || '无' }}
        </p>
        <p v-if="selectedRecord" class="feedback-seat" data-testid="opened-receipt">
          当前凭据：{{ selectedRecord.反馈编号 }}；
          回复席：{{ selectedRecord.回复席?.可发回复组?.join('、') || '无' }}；
          补核实席：{{ selectedRecord.回复席?.可补核实组?.join('、') || '无' }}；
          第一次受理编号：{{ selectedRecord.受理编号 || '未受理' }}
        </p>
        <table class="data-table">
          <thead>
            <tr>
              <th>反馈编号</th><th>涉及地块</th><th>受理编号</th><th>状态</th>
              <th>受理快照</th><th>核实材料</th><th>办结回复</th>
            </tr>
          </thead>
          <tbody>
            <tr v-for="record in feedbackDetail.反馈记录" :key="record.反馈编号" :data-testid="`receipt-${record.反馈编号}`">
              <td>{{ record.反馈编号 }}</td>
              <td>{{ record.涉及地块?.join('、') || record.签发时地块范围?.join('、') }}</td>
              <td>{{ record.受理编号 || '未受理' }}</td>
              <td>{{ record.状态 }}</td>
              <td>
                {{ record.受理快照?.受理编号 || '—' }}
                <small v-if="record.受理快照?.受理事项编号">
                  / {{ record.受理快照.受理地块?.join('、') }} / {{ record.受理快照.受理回执 }}
                </small>
                <small v-if="record.是否已办结 && record.回复">
                  / 办结回执 {{ record.回复.受理回执 }}（沿用 {{ record.回复.受理编号 }}）
                </small>
              </td>
              <td>
                <span v-for="(item, i) in record.核实材料" :key="i">
                  {{ item.核实组 }}：{{ item.核实内容 }}（沿用 {{ item.受理编号 }}）
                </span>
                <span v-if="!record.核实材料?.length">—</span>
              </td>
              <td>{{ record.回复 ? `${record.回复.回复组}：${record.回复.内容}` : '—' }}</td>
            </tr>
            <tr v-if="!feedbackDetail.反馈记录?.length">
              <td colspan="7" class="empty-state">该事项暂无反馈凭据</td>
            </tr>
          </tbody>
        </table>
      </div>
    </div>
  </section>
</template>

<script setup lang="ts">
import { computed, onMounted, ref } from 'vue'

import {
  createEntry,
  downloadEntries,
  getPublicDiscloseFeedback,
  getPublicDiscloseFeedbackByReceipt,
  listEntries,
  moduleMeta,
  runAction as applyAction,
} from '@/api/backend-service'
import type { DisclosureFeedbackDetail, EntryRow } from '@/data/types'

const props = defineProps<{ moduleKey: string }>()
const meta = moduleMeta(props.moduleKey)
const rows = ref<EntryRow[]>([])
const total = ref(0)
const errorMessage = ref('')
const filters = ref<Record<string, string>>({})
const filterFields = meta.fields.slice(0, 3)
const showCreate = ref(false)
const creating = ref(false)
const createValues = ref<Record<string, string>>({})
const stats = computed(() => [
  { label: meta.metrics[0], value: total.value },
  { label: meta.metrics[1], value: rows.value.filter((row) => row.status === meta.statuses[1]).length },
  {
    label: meta.metrics[2],
    value: rows.value.filter((row) => row.status === (meta.statuses.includes('已确认') ? '已确认' : meta.statuses[meta.statuses.length - 1])).length,
  },
])
const statusSummary = computed(() =>
  meta.statuses.map((status) => ({
    status,
    count: rows.value.filter((row) => String(row.status) === status).length,
  })),
)

function resetFilters() {
  filters.value = {}
  void reload()
}

async function exportRows() {
  errorMessage.value = ''
  try {
    await downloadEntries(meta.key, filters.value)
  } catch (error) {
    errorMessage.value = error instanceof Error ? error.message : '导出失败'
  }
}

function openCreate() {
  createValues.value = Object.fromEntries(meta.fields.map((field) => [field, '']))
  errorMessage.value = ''
  showCreate.value = true
}

async function submitCreate() {
  creating.value = true
  errorMessage.value = ''
  try {
    const result = await createEntry(meta.key, createValues.value)
    if (!result.ok) throw new Error(result.message)
    showCreate.value = false
    await reload()
  } catch (error) {
    errorMessage.value = error instanceof Error ? error.message : '登记失败'
  } finally {
    creating.value = false
  }
}

async function runAction(action: string, row: EntryRow) {
  errorMessage.value = ''
  try {
    const result = await applyAction(meta.key, Number(row.id), action)
    if (!result.ok) throw new Error(result.message)
    await reload()
  } catch (error) {
    errorMessage.value = error instanceof Error ? error.message : '操作失败'
  }
}

let requestNumber = 0
async function reload() {
  const current = ++requestNumber
  errorMessage.value = ''
  try {
    const payload = await listEntries(meta.key, filters.value)
    if (current !== requestNumber) return
    rows.value = payload.items
    total.value = payload.total
  } catch (error) {
    if (current === requestNumber) errorMessage.value = error instanceof Error ? error.message : '业务列表读取失败'
  }
}

const receiptNumber = ref('')
const feedbackDetail = ref<DisclosureFeedbackDetail | null>(null)
const feedbackError = ref('')
const selectedRecord = computed(() => feedbackDetail.value?.打开凭据 ?? null)

async function openFeedback(row: EntryRow) {
  feedbackError.value = ''
  try {
    feedbackDetail.value = await getPublicDiscloseFeedback(Number(row.id))
  } catch (error) {
    feedbackDetail.value = null
    feedbackError.value = error instanceof Error ? error.message : '反馈详情读取失败'
  }
}

async function lookupReceipt() {
  feedbackError.value = ''
  const number = receiptNumber.value.trim()
  if (!number) return
  try {
    feedbackDetail.value = await getPublicDiscloseFeedbackByReceipt(number)
  } catch (error) {
    feedbackDetail.value = null
    feedbackError.value = error instanceof Error ? error.message : '按反馈编号读取失败'
  }
}

onMounted(reload)
</script>
