import axios from 'axios'

// Vite proxies /api to the Flask backend (see vite.config.js). The same
// baseURL is used for the production build, so there is a single export of
// `api` and no duplicate declaration.
// The local Ollama generation model can take tens of seconds on first use, so
// the chat payload needs a longer timeout than the default. Generation is
// retried with a short backoff on the backend, so a dead server or a stalled
// model shows a readable error instead of a silent hang.
const api = axios.create({ baseURL: '/api', timeout: 300000 })

export async function listDocuments() {
  const { data } = await api.get('/documents')
  return data?.documents || []
}

export async function uploadDocument(file) {
  const formData = new FormData()
  formData.append('file', file)
  // Ingestion now runs in the background, so this resolves as soon as the file
  // is stored. The longer timeout only covers a slow link for a large file.
  const { data } = await api.post('/documents/upload', formData, { timeout: 180000 })
  return data
}

export async function deleteDocument(docId) {
  await api.delete(`/documents/${docId}`)
}

// The local Ollama generation model takes tens of seconds on first use, so the
// chat payload timeout must be much longer than the default. AskQuestion
// retries a few times with a short backoff on transport errors so a single
// blip (or a backend restart mid-request) does not silently lose the question.
const CHAT_RETRIES = 3
const CHAT_RETRY_DELAY_MS = 1500


async function askQuestionWithRetry(question, documentIds = null, sessionId = null, signal = undefined) {
  let lastError
  for (let attempt = 1; attempt <= CHAT_RETRIES; attempt += 1) {
    try {
      return await api.post(
        '/chat',
        { question, document_ids: documentIds, session_id: sessionId },
        { signal },
      )
    } catch (error) {
      lastError = error
      // A cancelled request (New chat / switching chats) must never be retried.
      if (axios.isCancel(error)) {
        throw error
      }
      // A real HTTP 4xx/5xx response is not retried either.
      const status = error?.response?.status
      if (status && status >= 400) {
        throw error
      }
      if (attempt === CHAT_RETRIES) {
        throw error
      }
      await new Promise((resolve) => setTimeout(resolve, CHAT_RETRY_DELAY_MS * attempt))
    }
  }
  throw lastError
}

export async function askQuestion(question, documentIds = null, sessionId = null, signal = undefined) {
  const response = await askQuestionWithRetry(question, documentIds, sessionId, signal)
  return response.data
}
export async function getSessionMessages(sessionId) {
  const { data } = await api.get(`/sessions/${sessionId}/messages`)
  return data?.messages || []
}

export function errorMessage(error) {
  // Axios exposes a timeout as no response at all (no `error.response`), so
  // the `request` branch can't tell a timeout from a refused connection.
  // Prefer a readable message for the chat payload timeout.
  if (error?.code === 'ECONNABORTED' || error?.message?.includes('timeout') || error?.message?.includes('Network Error')) {
    return 'The answer is taking longer than expected. This can happen while the local model loads. Check the backend logs and try again.'
  }
  const body = error?.response?.data
  if (body?.error) {
    return body.detail ? `${body.error}: ${body.detail}` : body.error
  }
  // Network/transport failure: never leak an axios stack trace to the UI.
  if (error?.request) {
    return 'The server is not reachable. Check that the backend is running.'
  }
  if (error?.message) {
    return error.message
  }
  return 'Request failed'
}
