import { ref, watch, onMounted } from 'vue'
import { useDocumentsStore } from '../stores/documents'
import { getSessionMessages } from '../api/client'

const KEY = 'rag_sessions_index'

function read() {
  try {
    const value = JSON.parse(localStorage.getItem(KEY))
    return Array.isArray(value) ? value : null
  } catch {
    return null
  }
}

function legacy() {
  const found = []
  try {
    for (let i = 0; i < sessionStorage.length; i++) {
      const key = sessionStorage.key(i) || ''
      const match = /^rag_session_title_(.+)$/.exec(key)
      if (match) {
        found.push({
          id: match[1],
          title: sessionStorage.getItem(key) || 'Untitled',
          updated: Date.now(),
          custom: false,
        })
      }
    }
  } catch {}
  return found
}

export function useSessionIndex(chat) {
  const sessions = ref(read() ?? legacy())
  const docs = useDocumentsStore()

  sessions.value.sort((a, b) => b.updated - a.updated)

  const persist = () => {
    try {
      localStorage.setItem(KEY, JSON.stringify(sessions.value))
    } catch {}
  }

  const firstQuestion = () => {
    const first = chat.messages.find((m) => m.role === 'user')
    const text = String(first?.text ?? '').trim()
    return text.length > 48 ? text.slice(0, 46) + '…' : text
  }

  function track() {
    const id = chat.sessionId
    if (!id) return
    let entry = sessions.value.find((s) => s.id === id)
    if (!entry) {
      entry = { id, title: firstQuestion() || 'New chat', updated: Date.now(), custom: false }
      sessions.value.push(entry)
    } else if (!entry.custom && (!entry.title || entry.title === 'New chat')) {
      const title = firstQuestion()
      if (title) entry.title = title
    }
    entry.updated = Date.now()
    persist()
  }

  async function hydrate(id) {
    const existing = sessions.value.find((s) => s.id === id)
    if (!existing) return
    if (existing.hydrated) return
    try {
      const history = await getSessionMessages(id)
      if (history.length) {
        existing.updated = new Date(history[0].created_at || 0).getTime() || Date.now()
        existing.hydrated = true
        sessions.value.sort((a, b) => b.updated - a.updated)
        persist()
      }
    } catch {
      // Keep the local index intact even when the backend is unreachable.
    }
  }

  function rename(id, title) {
    const entry = sessions.value.find((s) => s.id === id)
    const clean = String(title || '').trim()
    if (!entry || !clean) return
    entry.title = clean.slice(0, 80)
    entry.custom = true
    try {
      sessionStorage.setItem('rag_session_title_' + id, entry.title)
    } catch {}
    persist()
  }

  function remove(id) {
    sessions.value = sessions.value.filter((s) => s.id !== id)
    try {
      sessionStorage.removeItem('rag_session_title_' + id)
      sessionStorage.removeItem('rag_session_' + id)
    } catch {}
    persist()
  }

  watch(() => chat.sessionId, track, { immediate: true })
  watch(() => chat.messages.length, track, { flush: 'post' })

  watch(
    () => chat.messages.value?.[chat.messages.value.length - 1],
    (lastTurn) => {
      if (!lastTurn || lastTurn.role !== 'user') return
      const scope = lastTurn.meta?.scope
      if (scope && Array.isArray(scope) && scope.length) {
        const labelled = scope.map((id) => (typeof id === 'string' ? id : String(id)))
        const doc = docs.documents.find((d) => labelled.includes(d.id))
        if (doc) {
          lastTurn.meta = { ...lastTurn.meta, scope: labelled, scopeName: doc.filename }
        }
      }
    },
    { flush: 'sync' }
  )

  onMounted(() => {
    if (!chat.sessionId) return
    hydrate(chat.sessionId).catch(() => {})
    const existing = sessions.value.find((s) => s.id === chat.sessionId)
    if (existing) existing.hydrated = true
  })

  return { sessions, hydrate, rename, remove }
}