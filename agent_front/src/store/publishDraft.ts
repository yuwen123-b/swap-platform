import { ref } from 'vue'
import { defineStore } from 'pinia'
import type { PublishDraft } from '../types'

/**
 * 「AI 估价 → 一键发布」的跨页草稿（估价页 → 物品列表发布弹窗）。
 * 草稿含 File 对象，无法 JSON 序列化，只有同一次 SPA 会话内存引用能交出去。
 * 生命周期：setDraft → 发布弹窗预填 → 提交成功或关闭弹窗后 clearDraft。
 */
export const usePublishDraftStore = defineStore('publishDraft', () => {
  /** State：null 表示没有待发布的草稿 */
  const draft = ref<PublishDraft | null>(null)

  /** Action：写入草稿（浅拷贝，避免外部后续修改污染） */
  function setDraft(payload: PublishDraft | null): void {
    draft.value = payload ? { ...payload } : null
  }

  /** Action：清空草稿 */
  function clearDraft(): void {
    draft.value = null
  }

  return { draft, setDraft, clearDraft }
})
