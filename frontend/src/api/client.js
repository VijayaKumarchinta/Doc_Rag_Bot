import axios from 'axios'

// Vite proxies /api to the Flask backend (see vite.config.js). The same
// baseURL is used for the production build, so there is a single export of
// `api` and no duplicate declaration.
// Without a timeout a hung backend leaves the UI spinning forever.
const api = axios.create({ baseURL: '/api', timeout: 60000 })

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

export async function askQuestion(question, documentIds = null, sessionId = null) {
  const { data } = await api.post('/chat', {
    question,
    document_ids: documentIds,
    session_id: sessionId,
  })
  return data
}

export async function getSessionMessages(sessionId) {
  const { data } = await api.get(`/sessions/${sessionId}/messages`)
  return data?.messages || []
}

export function errorMessage(error) {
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
