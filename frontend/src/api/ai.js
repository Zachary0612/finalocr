/**
 * AI Assistant API — 对话、总结、检索
 */
import axios from 'axios'
import { aiApiBase, requestDefaults } from './runtime.js'

const aiApi = axios.create({ baseURL: aiApiBase('/ai'), ...requestDefaults })

/**
 * AI 对话
 * @param {{ batch_ids: string[], message: string, history: Array<{role:string,content:string}> }} payload
 */
export const aiChat = (payload) => aiApi.post('/chat', payload)

/**
 * AI 批次总结
 * @param {{ batch_ids: string[] }} payload
 */
export const aiSummarize = (payload) => aiApi.post('/summarize', payload)

/**
 * AI 内容检索
 * @param {string} q 搜索关键词
 * @param {{ batch_ids?: string, rerank?: boolean, page?: number, page_size?: number }} params
 */
export const aiSearch = (q, params = {}) =>
  aiApi.get('/search', { params: { q, ...params } })

/**
 * AI 文档分类 — 自动建议文种、主题和存放路径
 * @param {{ batch_id: string }} payload
 */
export const aiClassify = (payload) => aiApi.post('/classify', payload)

/**
 * AI OCR 纠错 — 修正单页识别错误
 * @param {{ page_id: string }} payload
 */
export const aiCorrectOcr = (payload) => aiApi.post('/correct-ocr', payload)

/**
 * 应用 OCR 纠错结果
 * @param {{ page_id: string, corrected_text: string }} payload
 */
export const aiApplyOcrCorrection = (payload) => aiApi.post('/apply-ocr-correction', payload)

/**
 * 对话历史 CRUD（数据库持久化，按用户隔离）
 */
export const listConversations = () => aiApi.get('/conversations')
export const getConversation = (id) => aiApi.get(`/conversations/${encodeURIComponent(id)}`)
export const saveConversation = (payload) => aiApi.put('/conversations', payload)
export const deleteConversationApi = (id) => aiApi.delete(`/conversations/${encodeURIComponent(id)}`)

/**
 * 获取批次列表（复用 archive API）
 */
export { listBatches } from './archive.js'
