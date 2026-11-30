import axios from 'axios'

const api = axios.create({ baseURL: '/api', timeout: 300000 })

const UPLOAD_TIMEOUT_MS = 180000
const CHAT_ATTEMPTS = 3
const CHAT_RETRY_DELAY_MS = 1500

export async function listDocuments() {
  const { data } = await api.get('/documents')
  return data?.documents || []
}

export async function uploadDocument(file) {
  const formData = new FormData()
  formData.append('file', file)
  const { data } = await api.post('/documents/upload', formData, { timeout: UPLOAD_TIMEOUT_MS })
  return data
}

export async function deleteDocument(docId) {
  await api.delete(`/documents/${docId}`)
}

export async function askQuestion(question, documentIds = null, sessionId = null, signal = undefined) {
  for (let attempt = 1; ; attempt += 1) {
    try {
      const { data } = await api.post(
        '/chat',
        { question, document_ids: documentIds, session_id: sessionId },
        { signal },
      )
      return data
    } catch (error) {
      const status = error?.response?.status
      if (axios.isCancel(error) || status >= 400 || attempt >= CHAT_ATTEMPTS) throw error
      await new Promise((resolve) => setTimeout(resolve, CHAT_RETRY_DELAY_MS * attempt))
    }
  }
}

export async function getSessionMessages(sessionId) {
  const { data } = await api.get(`/sessions/${sessionId}/messages`)
  return data?.messages || []
}

export function errorMessage(error) {
  if (
    error?.code === 'ECONNABORTED'
    || error?.message?.includes('timeout')
    || error?.message?.includes('Network Error')
  ) {
    return 'The answer is taking longer than expected. This can happen while the local model loads. Check the backend logs and try again.'
  }
  const body = error?.response?.data
  if (body?.error) {
    return body.detail ? `${body.error}: ${body.detail}` : body.error
  }
  if (error?.request) {
    return 'The server is not reachable. Check that the backend is running.'
  }
  return error?.message || 'Request failed'
}
