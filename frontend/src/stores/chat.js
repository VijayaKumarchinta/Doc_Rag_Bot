import { defineStore } from 'pinia'
import { ref } from 'vue'
import { askQuestion, getSessionMessages, errorMessage } from '../api/client'

// Session title is set from the first user question and saved to
// sessionStorage so the browser keeps its chat history across reloads.
const SESSION_KEY = 'rag_session_id'
const TITLE_KEY = 'rag_session_title'
const MAX_TITLE = 80

export const useChatStore = defineStore('chat', () => {
  const messages = ref([])
  const asking = ref(false)
  const sessionId = ref(null)
  const title = ref('')
  const restored = ref(false)

  function firstText(m) {
    return (m.text ?? m.content ?? '').trim()
  }

  async function saveSession(messagesSoFar, question) {
    if (sessionId.value) {
      sessionStorage.setItem(SESSION_KEY, sessionId.value)
      sessionStorage.setItem(TITLE_KEY, title.value || firstText(question))
    }
  }

  async function ask(text, documentIds = null) {
    const question = text.trim()
    if (!question || asking.value) return

    messages.value.push({ role: 'user', text: question, citations: [], openCitation: null })
    asking.value = true

    try {
      const data = await askQuestion(question, documentIds, sessionId.value)
      if (data.session_id) {
        sessionId.value = data.session_id
      }
      const assistantText = data.answer || 'No answer was returned.'
      const first = firstText(data)
      if (first) title.value = first.length > MAX_TITLE ? first.slice(0, MAX_TITLE) + '…' : first
      messages.value.push({
        role: 'assistant',
        text: assistantText,
        citations: data.citations || [],
        openCitation: null,
        intent: data.intent,
      })
      await saveSession(messages.value, text)
    } catch (e) {
      messages.value.push({
        role: 'assistant',
        text: errorMessage(e),
        citations: [],
        openCitation: null,
      })
    } finally {
      asking.value = false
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
    try {
      const history = await getSessionMessages(savedId)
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
      // Session gone or backend unreachable: start fresh silently.
      sessionId.value = null
      sessionStorage.removeItem(SESSION_KEY)
      sessionStorage.removeItem(TITLE_KEY)
    }
  }

  function toggleCitation(message, citation) {
    message.openCitation = message.openCitation === citation ? null : citation
  }

  function clear() {
    messages.value = []
    title.value = ''
    sessionId.value = null
    restored.value = false
    sessionStorage.removeItem(SESSION_KEY)
    sessionStorage.removeItem(TITLE_KEY)
  }

  return { messages, asking, sessionId, title, restored, ask, restore, toggleCitation, clear }
})
