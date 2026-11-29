import { defineStore } from 'pinia'
import { ref } from 'vue'
import { askQuestion, getSessionMessages, errorMessage } from '../api/client'

const SESSION_KEY = 'rag_session_id'
const TITLE_KEY = 'rag_session_title'
const MAX_TITLE = 80

export const useChatStore = defineStore('chat', () => {
  const messages = ref([])
  const asking = ref(false)
  const sessionId = ref(null)
  const title = ref('')
  const restored = ref(false)

  // Every "New chat" / chat switch bumps `generation`. A reply that belongs to
  // an older generation is dropped, so it can never appear in the new chat.
  let generation = 0
  let controller = null

  function firstText(m) {
    return (m.text ?? m.content ?? '').trim()
  }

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

  async function ask(text, documentIds = null) {
    const question = text.trim()
    if (!question || asking.value) return

    ensureSession()
    const myGeneration = generation
    controller = new AbortController()
    const { signal } = controller

    messages.value.push({ role: 'user', text: question, citations: [], openCitation: null })
    asking.value = true

    try {
      const data = await askQuestion(question, documentIds, sessionId.value, signal)
      if (myGeneration !== generation) return // chat was reset while waiting

      if (data?.session_id) {
        sessionId.value = data.session_id
      } else {
        sessionId.value = sessionStorage.getItem(SESSION_KEY) || sessionId.value
      }

      const assistantText = (typeof data?.answer === 'string' ? data.answer : '').trim()
        || 'The backend returned an empty answer. Check the backend log.'

      if (!title.value) {
        title.value = question.length > MAX_TITLE ? question.slice(0, MAX_TITLE) + '…' : question
      }

      messages.value.push({
        role: 'assistant',
        text: assistantText,
        citations: data?.citations || [],
        openCitation: null,
        intent: data?.intent,
      })
      saveSession()
    } catch (e) {
      if (myGeneration !== generation) return // cancelled on purpose: stay silent
      messages.value.push({
        role: 'assistant',
        text: errorMessage(e),
        citations: [],
        openCitation: null,
      })
    } finally {
      if (myGeneration === generation) {
        asking.value = false
        controller = null
      }
    }
  }

  // Reload the saved session once, so a refresh does not discard backend history.
  async function restore() {
    if (restored.value) return
    restored.value = true

    const savedId = sessionStorage.getItem(SESSION_KEY)
    const savedTitle = sessionStorage.getItem(TITLE_KEY)
    if (!savedId) return

    sessionId.value = savedId
    if (savedTitle) title.value = savedTitle
    if (savedId !== sessionId.value) sessionId.value = savedId
    const myGeneration = generation
    try {
      const history = await getSessionMessages(savedId)
      if (myGeneration !== generation) return
      if (history.length) {
        messages.value = history.map((m) => ({
          role: m.role,
          text: firstText(m),
          content: firstText(m),
          citations: m.citations || [],
          openCitation: m.openCitation || null,
        }))
      }
    } catch {
      if (myGeneration !== generation) return
      sessionId.value = null
      sessionStorage.removeItem(SESSION_KEY)
      sessionStorage.removeItem(TITLE_KEY)
    }
  }

  // Open another saved chat from the sidebar.
  async function openSession(id) {
    cancelPending()
    messages.value = []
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

  // "New chat" / "Clear conversation": drop any pending question too.
  function clear() {
    cancelPending()
    messages.value = []
    title.value = ''
    sessionId.value = null
    restored.value = false
    sessionStorage.removeItem(SESSION_KEY)
    sessionStorage.removeItem(TITLE_KEY)
  }

  return {
    messages, asking, sessionId, title, restored,
    ask, restore, openSession, toggleCitation, clear,
  }
})