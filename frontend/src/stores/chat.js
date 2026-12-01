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
  const MAX_HISTORY = 50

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
    const trimmed = text.trim()
    const now = Date.now()
    const last = questionHistory.value[questionHistory.value.length - 1]
    // Collapse rapid repeats: same question within a 3s window is a duplicate,
    // so re-sending a question does not create a second placeholder in history.
    if (last && last.text === trimmed && now - last.timestamp < 3000) {
      last.timestamp = now
      return last
    }
    questionCounter += 1
    const entry = { id: questionCounter, text: trimmed, timestamp: now, inFlight: false }
    questionHistory.value.push(entry)
    // Keep history bounded to prevent memory growth over long sessions
    if (questionHistory.value.length > MAX_HISTORY) {
      questionHistory.value = questionHistory.value.slice(-MAX_HISTORY)
      // Re-number to keep IDs compact after trimming
      questionHistory.value.forEach((e, i) => { e.id = i + 1 })
    }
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
      followUp: data?.follow_up || null,
    }
  }

  async function send(question, { documentIds = null, entry = null } = {}) {
    const trimmed = (question || '').trim()
    if (!trimmed) return null
    const historyEntry = entry || recordQuestion(trimmed)
    historyEntry.inFlight = true

    const myGeneration = generation
    controller = new AbortController()
    const { signal } = controller

    messages.value.push({ role: 'user', text: trimmed, citations: [], openCitation: null })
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
    if (!question) return null
    ensureSession()
    // Cancel any in-flight request before sending the new question so the user
    // is never blocked by a slow model. The abort controller disconnects the
    // pending request, and the generation counter drops the stale reply.
    if (asking.value) {
      generation += 1
      if (controller) {
        controller.abort()
        controller = null
      }
      asking.value = false
    }
    return send(question, { documentIds })
  }

  async function askWithScope(text, scopeIds = null) {
    const question = text.trim()
    if (!question) return null
    const ids = scopeIds && scopeIds.length ? scopeIds : null
    return ask(question, ids)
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
          citations: Array.isArray(m.citations) ? m.citations : [],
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

  async function editQuestion(index, newText, originalText) {
    const entry = index >= 0 ? questionHistory.value[index] : null
    const question = (newText || '').trim()
    if (!question) return null
    if (asking.value) cancelPending()

    if (entry) {
      if (entry.inFlight) return null
      const turn = messages.value.findIndex((m) => m.role === 'user' && m.text === entry.text)
      if (turn >= 0) {
        const drop = messages.value[turn + 1]?.role === 'assistant' ? 2 : 1
        messages.value.splice(turn, drop)
      }
      entry.text = question
      return send(question, { entry })
    }

    // No questionHistory entry (e.g. restored session): locate the user turn in
    // messages by the original text and splice it out before resending.
    const searchText = originalText || question
    const turn = messages.value.findIndex(
      (m) => m.role === 'user' && m.text === searchText,
    )
    if (turn < 0) return null
    const drop = messages.value[turn + 1]?.role === 'assistant' ? 2 : 1
    messages.value.splice(turn, drop)
    const historyEntry = recordQuestion(question)
    return send(question, { entry: historyEntry })
  }

   function saveSession() {
    try {
      if (!sessionId.value) return
      sessionStorage.setItem(SESSION_KEY, String(sessionId.value))
      if (title.value) sessionStorage.setItem(TITLE_KEY, title.value)
    } catch {}
  }

  function setSessionIndex(index) {
    sessionIndex = index
    if (sessionIndex && sessionId.value) {
      sessionIndex.hydrate(sessionId.value).catch(() => {})
    }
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

  function resendLastUserQuestion() {
    const lastUser = messages.value
      .filter((m) => m.role === 'user')
      .at(-1)
    if (!lastUser) return null
    return ask(lastUser.text)
  }

  return {
    messages, asking, sessionId, title, restored, questionHistory,
    ask, askWithScope, restore, openSession, toggleCitation, editQuestion, clear, setSessionIndex,
    resendLastUserQuestion,
  }
})
