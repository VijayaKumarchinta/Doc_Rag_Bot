import axios from 'axios'

const api = axios.create({ baseURL: '/api', timeout: 300000 })

const UPLOAD_TIMEOUT_MS = 180000
const UPLOAD_RETRIES = 2
const UPLOAD_RETRY_DELAY_MS = 1500
const CHAT_ATTEMPTS = 3
const CHAT_RETRY_DELAY_MS = 1500

export async function listDocuments() {
  const { data } = await api.get('/documents')
  if (Array.isArray(data)) return data
  return Array.isArray(data?.documents) ? data.documents : []
}

export async function uploadDocument(file) {
  const formData = new FormData()
  formData.append('file', file)
  for (let attempt = 1; ; attempt += 1) {
    try {
      const { data } = await api.post('/documents/upload', formData, {
        timeout: UPLOAD_TIMEOUT_MS,
      })
      return data
    } catch (error) {
      const status = error?.response?.status
      const retryable = !status || status >= 500
      if (!retryable || attempt >= UPLOAD_RETRIES + 1) throw error
      await new Promise((resolve) => setTimeout(resolve, UPLOAD_RETRY_DELAY_MS))
    }
  }
}

export async function deleteDocument(docId) {
  await api.delete(`/documents/${docId}`)
}

export async function askQuestion(question, documentIds = null, sessionId = null, signal = undefined) {
  for (let attempt = 1; ; attempt += 1) {
    try {
      const { data } = await api.post(
        '/chat',
        { question, document_ids: documentIds ?? [], session_id: sessionId },
        { signal },
      )
      return data
    } catch (error) {
      const status = error?.response?.status
      const retryable = !status || status === 502 || status === 503
      if (axios.isCancel(error) || !retryable || attempt >= CHAT_ATTEMPTS) throw error
      await new Promise((resolve) => setTimeout(resolve, CHAT_RETRY_DELAY_MS * attempt))
    }
  }
}

export async function getSessionMessages(sessionId) {
  const { data } = await api.get(`/sessions/${sessionId}/messages`)
  return Array.isArray(data?.messages) ? data.messages : []
}

export function errorMessage(error) {
  const body = error?.response?.data
  const detail = body?.detail
  if (body?.error) {
    return detail
      ? `${body.error}: ${detail}`
      : String(body.error)
  }
  if (error?.response?.statusText) {
    return error.response.statusText
  }
  if (error?.request && !error?.response) {
    return 'The server is not reachable. Check that the backend is running.'
  }
  if (error?.code === 'ECONNABORTED' || error?.message?.includes('timeout')) {
    return 'The operation timed out. If a model is loading, check the backend logs and try again.'
  }
  if (error?.response?.data && typeof error.response.data === 'string') {
    return error.response.data
  }
  return error?.message || 'Request failed'
}