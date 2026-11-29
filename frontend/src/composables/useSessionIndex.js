import { ref, watch } from 'vue'

// Keeps a small, durable index of chat sessions (id, title, last activity) in
// localStorage. The messages themselves are still restored by chat.restore().
const KEY = 'rag_sessions_index'

function read() {
  try {
    const value = JSON.parse(localStorage.getItem(KEY))
    return Array.isArray(value) ? value : null
  } catch {
    return null
  }
}

// One-time import of titles the older UI left in sessionStorage.
function legacy() {
  const found = []
  try {
    for (let i = 0; i < sessionStorage.length; i++) {
      const match = /^rag_session_title_(.+)$/.exec(sessionStorage.key(i) || '')
      if (match) {
        found.push({
          id: match[1],
          title: sessionStorage.getItem(sessionStorage.key(i)) || 'Untitled',
          updated: Date.now(),
          custom: false,
        })
      }
    }
  } catch {
    /* storage unavailable */
  }
  return found
}

export function useSessionIndex(chat) {
  const sessions = ref(read() ?? legacy())

  // Sort newest first so the sidebar shows the most recent chat at the top.
  sessions.value.sort((a, b) => b.updated - a.updated)

  const persist = () => {
    try {
      localStorage.setItem(KEY, JSON.stringify(sessions.value))
    } catch {
      /* storage unavailable */
    }
  }

  const firstQuestion = () => {
    const first = (chat.messages || []).find((m) => m.role === 'user')
    const text = String(first?.text ?? first?.content ?? '').trim()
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

  function touch() {
    const entry = sessions.value.find((s) => s.id === chat.sessionId)
    if (entry) {
      entry.updated = Date.now()
      persist()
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
    } catch {
      /* storage unavailable */
    }
    persist()
  }

  function remove(id) {
    sessions.value = sessions.value.filter((s) => s.id !== id)
    try {
      sessionStorage.removeItem('rag_session_title_' + id)
      sessionStorage.removeItem('rag_session_' + id)
    } catch {
      /* storage unavailable */
    }
    persist()
  }

  watch(() => chat.sessionId, track, { immediate: true })
  watch(
    () => (chat.messages || []).length,
    () => {
      // Debounce: only track/touch when message count actually changes
      // to avoid HMR loops from rapid re-renders.
      track()
      touch()
    },
    { flush: 'post' },
  )

  return { sessions, rename, remove }
}