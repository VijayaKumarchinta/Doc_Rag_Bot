import { defineStore } from 'pinia'
import { ref } from 'vue'
import { askQuestion, getSessionMessages, errorMessage } from '../api/client'

const SESSION_KEY = 'rag_session_id'
const TITLE_KEY = 'rag_session_title'
const MAX_TITLE = 80
const EMPTY_ANSWER = 'The backend returned an empty answer. Check the backend log.'

export const useChatStore = defineStore('chat', () => {
  let sessionIndex = null

  const messages = ref([])
  const asking = ref(false)
  const sessionId = ref(null)
  const title = ref('')
  const restored = ref(false)

  const questionHistory = ref([])
  let questionCounter = 0

  let generation = 0
  let controller = null

  function cancelPending() {
    generation += 1
    if (controller) {
      controller.abort()
      controller = null
    }
    asking.value = false
  }

  function ensureSession() {
    if (!sessionId.value) {
      sessionId.value = sessionStorage.getItem(SESSION_KEY) || crypto.randomUUID()
    }
  }

  function recordQuestion(text) {
    questionCounter += 1
    const entry = { id: questionCounter, text, timestamp: Date.now(), inFlight: false }
    questionHistory.value.push(entry)
    return entry
  }

  function answerMessage(data) {
    const text = (typeof data?.answer === 'string' ? data.answer : '').trim() || EMPTY_ANSWER
    return {
      role: 'assistant',
      text,
      citations: data?.citations || [],
      openCitation: null,
      intent: data?.intent,
    }
  }

  async function send(question, { documentIds = null, entry = null } = {}) {
    const historyEntry = entry || recordQuestion(question)
    historyEntry.inFlight = true

    const myGeneration = generation
    controller = new AbortController()
    const { signal } = controller

    messages.value.push({ role: 'user', text: question, citations: [], openCitation: null })
    asking.value = true

    try {
      const data = await askQuestion(question, documentIds, sessionId.value, signal)
      if (myGeneration !== generation) return null
      if (data?.session_id) sessionId.value = data.session_id

      if (!title.value) {
        title.value = question.length > MAX_TITLE ? question.slice(0, MAX_TITLE) + '…' : question
      }
      messages.value.push(answerMessage(data))
      saveSession()
    } catch (e) {
      if (myGeneration !== generation) return null
      messages.value.push({
        role: 'assistant',
        text: errorMessage(e),
        citations: [],
        openCitation: null,
      })
      saveSession()
    } finally {
      historyEntry.inFlight = false
      if (myGeneration === generation) {
        asking.value = false
        controller = null
      }
    }
    return messages.value.length - 1
  }

  async function ask(text, documentIds = null) {
    const question = text.trim()
    if (!question || asking.value) return null
    ensureSession()
    return send(question, { documentIds })
  }

  async function restore() {
    if (restored.value) return
    restored.value = true

    const savedId = sessionStorage.getItem(SESSION_KEY)
    if (!savedId) return
    sessionId.value = savedId
    const savedTitle = sessionStorage.getItem(TITLE_KEY)
    if (savedTitle) title.value = savedTitle

    const myGeneration = generation
    try {
      const history = await getSessionMessages(savedId)
      if (myGeneration !== generation) return
      if (history.length) {
        messages.value = history.map((m) => ({
          role: m.role,
          text: (m.content ?? m.text ?? '').trim(),
          citations: m.citations || [],
          openCitation: null,
        }))
      }
    } catch {
      if (myGeneration !== generation) return
      sessionId.value = null
      sessionStorage.removeItem(SESSION_KEY)
      sessionStorage.removeItem(TITLE_KEY)
    }
  }

  async function openSession(id) {
    cancelPending()
    messages.value = []
    questionHistory.value = []
    title.value = ''
    sessionId.value = id
    restored.value = false
    sessionStorage.setItem(SESSION_KEY, id)
    sessionStorage.removeItem(TITLE_KEY)
    await restore()
  }

  function toggleCitation(message, citation) {
    message.openCitation = message.openCitation === citation ? null : citation
  }

  async function editQuestion(index, newText) {
    const entry = questionHistory.value[index]
    const question = (newText || '').trim()
    if (!entry || entry.inFlight || !question) return null
    if (asking.value) cancelPending()

    const turn = messages.value.findIndex((m) => m.role === 'user' && m.text === entry.text)
    if (turn >= 0) {
      const drop = messages.value[turn + 1]?.role === 'assistant' ? 2 : 1
      messages.value.splice(turn, drop)
    }
    entry.text = question
    return send(question, { entry })
  }

  function saveSession() {
    try {
      if (!sessionId.value) return
      sessionStorage.setItem(SESSION_KEY, sessionId.value)
      if (title.value) sessionStorage.setItem(TITLE_KEY, title.value)
      if (sessionIndex) sessionIndex.rename(sessionId.value, title.value)
    } catch {}
  }

  function setSessionIndex(index) {
    sessionIndex = index
  }

  function clear() {
    cancelPending()
    messages.value = []
    questionHistory.value = []
    title.value = ''
    sessionId.value = null
    restored.value = false
    sessionStorage.removeItem(SESSION_KEY)
    sessionStorage.removeItem(TITLE_KEY)
  }

  return {
    messages, asking, sessionId, title, restored, questionHistory,
    ask, restore, openSession, toggleCitation, editQuestion, clear, setSessionIndex,
  }
})
