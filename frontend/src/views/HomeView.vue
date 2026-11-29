<template>
  <div class="page" :class="{ dark: theme === 'dark' }">
    <header class="topbar">
      <button type="button" class="icon-btn show-narrow" aria-label="Open chats" @click="openDrawer('side')">
        <svg viewBox="0 0 24 24" width="18" height="18" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><line x1="4" y1="6" x2="20" y2="6"/><line x1="4" y1="12" x2="20" y2="12"/><line x1="4" y1="18" x2="20" y2="18"/></svg>
      </button>
      <div class="logo">
        <div class="logo-mark" aria-hidden="true">R</div>
        <div class="logo-text">
          <h1>Document RAG</h1>
          <p>Enterprise Document Q&amp;A</p>
        </div>
      </div>
      <div class="top-actions">
        <button type="button" class="docs-toggle show-mid" @click="openDrawer('rail')">
          Documents <span class="count">{{ docs.documents.length }}</span>
        </button>
        <button
          type="button"
          class="icon-btn"
          :aria-label="theme === 'dark' ? 'Switch to light theme' : 'Switch to dark theme'"
          @click="theme = theme === 'dark' ? 'light' : 'dark'"
        >
          <svg v-if="theme === 'light'" viewBox="0 0 24 24" width="18" height="18" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M21 12.79A9 9 0 1 1 11.21 3 7 7 0 0 0 21 12.79z"/></svg>
          <svg v-else viewBox="0 0 24 24" width="18" height="18" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><circle cx="12" cy="12" r="4"/><path d="M12 2v2M12 20v2M4.9 4.9l1.4 1.4M17.7 17.7l1.4 1.4M2 12h2M20 12h2M4.9 19.1l1.4-1.4M17.7 6.3l1.4-1.4"/></svg>
        </button>
      </div>
    </header>

    <div class="layout">
      <!-- Left: chat sessions -->
      <aside class="panel sidebar" :class="{ open: drawer === 'side' }" aria-label="Chat sessions">
        <div class="panel-head">
          <h2>Chats</h2>
          <button type="button" class="icon-btn small close-side" aria-label="Close chat list" @click="drawer = ''">
            <svg viewBox="0 0 24 24" width="16" height="16" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M18 6 6 18"/><path d="m6 6 12 12"/></svg>
          </button>
        </div>
        <button type="button" class="new-chat" @click="newChat">
          <svg viewBox="0 0 24 24" width="14" height="14" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><line x1="12" y1="5" x2="12" y2="19"/><line x1="5" y1="12" x2="19" y2="12"/></svg>
          New chat
        </button>
        <SessionList
          :sessions="sessionIndex.sessions.value"
          :active-id="chat.sessionId"
          @select="switchSession"
          @rename="sessionIndex.rename"
          @remove="removeSession"
        />
      </aside>

      <!-- Centre: conversation -->
      <main class="chat">
        <div class="chat-header">
          <h2 class="chat-title">{{ chatTitle }}</h2>
          <button
            v-if="chat.messages.length"
            type="button"
            class="icon-btn small"
            aria-label="Clear conversation"
            title="Clear conversation"
            @click="chat.clear()"
          >
            <svg viewBox="0 0 24 24" width="16" height="16" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M3 6h18"/><path d="M8 6V4a1 1 0 0 1 1-1h6a1 1 0 0 1 1 1v2"/><path d="M19 6v12a2 2 0 0 1-2 2H7a2 2 0 0 1-2-2V6"/></svg>
          </button>
        </div>

        <div ref="scrollBox" class="messages">
          <div v-if="!chat.messages.length" class="welcome">
            <div class="welcome-avatar" aria-hidden="true">
              <svg viewBox="0 0 24 24" width="24" height="24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M14 2H6a2 2 0 0 0-2 2v16a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V8z"/><path d="M14 2v6h6"/></svg>
            </div>
            <h2>Ask your documents</h2>
            <p class="welcome-text">
              Answers come only from your PDF, Excel and CSV files, and every answer shows the file and page or rows it came from.
            </p>
            <div v-if="hasReadyDocs" class="quick-questions">
              <button v-for="q in quickQuestions" :key="q" type="button" class="quick" @click="chat.ask(q, null)">{{ q }}</button>
            </div>
            <button v-else type="button" class="quick primary" @click="addDocuments">Add documents</button>
          </div>

          <ChatMessage v-for="(message, index) in chat.messages" :key="index" :message="message" />

          <p v-if="chat.asking" class="status" role="status"><span class="spinner" aria-hidden="true"></span> Searching your documents…</p>
          <p v-if="chat.error" class="error" role="alert">{{ chat.error }}</p>
        </div>

        <ChatComposer />
      </main>

      <!-- Right: documents -->
      <aside class="panel rail" :class="{ open: drawer === 'rail' }" aria-label="Documents">
        <div class="panel-head">
          <h2>Documents <span class="count">{{ docs.documents.length }}</span></h2>
          <button type="button" class="icon-btn small close-rail" aria-label="Close documents" @click="drawer = ''">
            <svg viewBox="0 0 24 24" width="16" height="16" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M18 6 6 18"/><path d="m6 6 12 12"/></svg>
          </button>
        </div>
        <UploadPanel
          ref="uploadPanel"
          @upload-started="docs.uploading = true"
          @upload-finished="docs.uploading = false"
          @upload-error="docs.error = $event"
        />
        <DocumentList :highlighted-id="docs.highlightedId" />
        <p v-if="docs.error && !docs.documents.length" class="error" role="alert">{{ docs.error }}</p>
        <p v-if="docs.confirmingId" class="confirm" role="alertdialog">
          <span>This removes the document and its indexed content.</span>
          <span class="confirm-actions">
            <button type="button" class="danger" @click="docs.remove(docs.confirmingId, { confirm: true })">Remove</button>
            <button type="button" @click="docs.confirmingId = null">Cancel</button>
          </span>
        </p>
      </aside>
    </div>

    <div v-if="drawer" class="scrim" @click="drawer = ''"></div>
  </div>
</template>

<script setup>
import { computed, nextTick, onBeforeUnmount, onMounted, ref, watch } from 'vue'
import ChatComposer from '../components/ChatComposer.vue'
import ChatMessage from '../components/ChatMessage.vue'
import DocumentList from '../components/DocumentList.vue'
import SessionList from '../components/SessionList.vue'
import UploadPanel from '../components/UploadPanel.vue'
import { useSessionIndex } from '../composables/useSessionIndex'
import { useChatStore } from '../stores/chat'
import { useDocumentsStore } from '../stores/documents'

const docs = useDocumentsStore()
const chat = useChatStore()
const sessionIndex = useSessionIndex(chat)

const scrollBox = ref(null)
const uploadPanel = ref(null)
const drawer = ref('') // '', 'side' or 'rail' (only used on narrow screens)

const quickQuestions = ['Summarize my documents', 'What are the key points in each file?']
const hasReadyDocs = computed(() => docs.documents.some((d) => d.status === 'embedded'))

const chatTitle = computed(() => {
  const entry = sessionIndex.sessions.value.find((s) => s.id === chat.sessionId)
  return entry?.title || chat.title || 'New chat'
})

// Theme: remember the choice, otherwise follow the system setting.
function initialTheme() {
  try {
    const saved = localStorage.getItem('rag_theme')
    if (saved === 'dark' || saved === 'light') return saved
  } catch {
    /* storage unavailable */
  }
  return window.matchMedia?.('(prefers-color-scheme: dark)').matches ? 'dark' : 'light'
}
const theme = ref(initialTheme())
watch(theme, (value) => {
  try {
    localStorage.setItem('rag_theme', value)
  } catch {
    /* storage unavailable */
  }
})

function openDrawer(name) {
  drawer.value = name
}

function switchSession(id) {
  drawer.value = ''
  if (id === chat.sessionId) return
  chat.sessionId = id
  try {
    sessionStorage.setItem('rag_session_id', id)
  } catch {
    /* storage unavailable */
  }
  chat.restore()
}

function newChat() {
  chat.clear()
  chat.sessionId = null
  try {
    sessionStorage.removeItem('rag_session_id')
  } catch {
    /* storage unavailable */
  }
  drawer.value = ''
}

function removeSession(id) {
  const wasCurrent = id === chat.sessionId
  sessionIndex.remove(id)
  if (wasCurrent) newChat()
}

function addDocuments() {
  if (uploadPanel.value) uploadPanel.value.pick()
}

function onKeydown(event) {
  if (event.key === 'Escape') drawer.value = ''
}

watch(
  () => [chat.messages.length, chat.asking],
  async () => {
    await nextTick()
    if (scrollBox.value) scrollBox.value.scrollTop = scrollBox.value.scrollHeight
  },
  { flush: 'post' },
)

onMounted(() => {
  window.addEventListener('keydown', onKeydown)
  docs.refresh()
  chat.restore()
})
onBeforeUnmount(() => window.removeEventListener('keydown', onKeydown))
</script>

<style scoped>
.page { font-family: 'IBM Plex Sans', system-ui, -apple-system, sans-serif; color: var(--ink); background: var(--bg); height: 100vh; height: 100dvh; display: flex; flex-direction: column; overflow: hidden; }

.topbar { display: flex; align-items: center; gap: 0.75rem; padding: 0.6rem 1rem; border-bottom: 1px solid var(--border); background: var(--surface); flex-shrink: 0; }
.logo { display: flex; align-items: center; gap: 0.6rem; flex: 1; min-width: 0; }
.logo-mark { width: 2.25rem; height: 2.25rem; display: flex; align-items: center; justify-content: center; background: var(--primary); border-radius: var(--radius-sm); color: #fff; font-weight: 700; flex-shrink: 0; }
.logo-text h1 { margin: 0; font-size: 1rem; line-height: 1.2; }
.logo-text p { margin: 0; font-size: 0.7rem; color: var(--muted); }
.top-actions { display: flex; align-items: center; gap: 0.5rem; }

.icon-btn { display: inline-flex; align-items: center; justify-content: center; width: 2.25rem; height: 2.25rem; padding: 0; border: 1px solid var(--border); border-radius: var(--radius-sm); background: var(--surface); color: var(--muted); cursor: pointer; flex-shrink: 0; }
.icon-btn.small { width: 1.9rem; height: 1.9rem; }
.icon-btn:hover { color: var(--primary); border-color: var(--primary); }
.icon-btn:focus-visible, .docs-toggle:focus-visible, .new-chat:focus-visible, .quick:focus-visible { outline: 2px solid var(--primary); outline-offset: 2px; }
.docs-toggle { display: inline-flex; align-items: center; gap: 0.4rem; height: 2.25rem; padding: 0 0.75rem; border: 1px solid var(--border); border-radius: var(--radius-sm); background: var(--surface); color: var(--ink); font: inherit; font-size: 0.85rem; cursor: pointer; }
.count { display: inline-block; min-width: 1.2rem; padding: 0 0.35rem; border-radius: 999px; background: var(--info-tint); color: var(--primary); font-size: 0.7rem; text-align: center; letter-spacing: 0; text-transform: none; }

.layout { flex: 1; min-height: 0; display: grid; grid-template-columns: 260px minmax(0, 1fr) 300px; }
.panel { display: flex; flex-direction: column; min-height: 0; background: var(--bg); overflow: hidden; }
.sidebar { border-right: 1px solid var(--border); }
.rail { border-left: 1px solid var(--border); overflow-y: auto; }
.panel-head { display: flex; align-items: center; justify-content: space-between; padding: 0.75rem 0.75rem 0.5rem 1rem; }
.panel-head h2 { margin: 0; font-size: 0.72rem; text-transform: uppercase; letter-spacing: 0.05em; color: var(--muted); display: flex; align-items: center; gap: 0.4rem; }

.new-chat { display: flex; align-items: center; gap: 0.5rem; margin: 0.25rem 0.75rem 0.5rem; padding: 0.55rem 0.75rem; border: 1px solid var(--border); border-radius: var(--radius-sm); background: var(--surface); color: var(--ink); font: inherit; font-size: 0.85rem; font-weight: 500; cursor: pointer; }
.new-chat:hover { border-color: var(--primary); color: var(--primary); }

.chat { display: flex; flex-direction: column; min-width: 0; min-height: 0; background: var(--surface); }
.chat-header { display: flex; align-items: center; justify-content: space-between; gap: 0.5rem; padding: 0.6rem 1rem; border-bottom: 1px solid var(--border); min-height: 3.25rem; }
.chat-title { margin: 0; font-size: 0.9rem; font-weight: 600; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
.messages { flex: 1; overflow-y: auto; padding: 1.25rem 1.25rem 0.75rem; display: flex; flex-direction: column; gap: 0.9rem; }

.welcome { align-self: center; text-align: center; max-width: 30rem; margin-top: 6vh; }
.welcome-avatar { width: 3.25rem; height: 3.25rem; margin: 0 auto 0.75rem; display: flex; align-items: center; justify-content: center; background: var(--primary); color: #fff; border-radius: 999px; }
.welcome h2 { margin: 0 0 0.4rem; font-size: 1.3rem; }
.welcome-text { margin: 0 0 1rem; color: var(--muted); font-size: 0.9rem; line-height: 1.5; }
.quick-questions { display: flex; flex-wrap: wrap; gap: 0.5rem; justify-content: center; }
.quick { padding: 0.45rem 0.85rem; border: 1px solid var(--border); border-radius: 999px; background: var(--surface); color: var(--ink); font: inherit; font-size: 0.82rem; cursor: pointer; }
.quick:hover { border-color: var(--primary); color: var(--primary); }
.quick.primary { background: var(--primary); border-color: var(--primary); color: #fff; }
.quick.primary:hover { background: var(--primary-dark); color: #fff; }

.status { display: flex; align-items: center; gap: 0.5rem; margin: 0; font-size: 0.8rem; color: var(--muted); }
.error { margin: 0.5rem 0.75rem; padding: 0.5rem 0.65rem; font-size: 0.78rem; color: var(--error); background: var(--error-tint); border: 1px solid var(--error-border); border-radius: 0.4rem; }
.confirm { display: flex; flex-direction: column; gap: 0.5rem; margin: 0 0.75rem 0.75rem; padding: 0.6rem; font-size: 0.78rem; border: 1px solid var(--error-border); border-radius: var(--radius-sm); background: var(--error-tint); }
.confirm-actions { display: flex; gap: 0.4rem; }
.confirm button { padding: 0.25rem 0.6rem; font: inherit; font-size: 0.75rem; border: 1px solid var(--border); border-radius: 6px; background: var(--surface); color: var(--ink); cursor: pointer; }
.confirm button.danger { background: var(--error); border-color: var(--error); color: #fff; }

.show-narrow, .show-mid, .close-side, .close-rail { display: none; }
.scrim { position: fixed; inset: 0; background: rgb(0 0 0 / 0.4); z-index: 20; }

/* Tablet: documents become a right-hand drawer. */
@media (max-width: 1100px) {
  .layout { grid-template-columns: 260px minmax(0, 1fr); }
  .rail { position: fixed; top: 0; right: 0; bottom: 0; width: min(320px, 90vw); z-index: 30; transform: translateX(100%); transition: transform 0.2s ease; border-left: 1px solid var(--border); }
  .rail.open { transform: none; }
  .show-mid, .close-rail { display: inline-flex; }
}

/* Mobile: chats become a left-hand drawer as well. */
@media (max-width: 760px) {
  .layout { grid-template-columns: minmax(0, 1fr); }
  .sidebar { position: fixed; top: 0; left: 0; bottom: 0; width: min(300px, 90vw); z-index: 30; transform: translateX(-100%); transition: transform 0.2s ease; border-right: 1px solid var(--border); }
  .sidebar.open { transform: none; }
  .show-narrow, .close-side { display: inline-flex; }
  .logo-text p { display: none; }
}

@media (prefers-reduced-motion: reduce) {
  .rail, .sidebar { transition: none !important; }
  :global(.spinner) { animation: none !important; }
}
</style>

<style>
:root {
  --primary: #2563eb;
  --primary-dark: #1d4ed8;
  --bg: #f9fafb;
  --surface: #ffffff;
  --ink: #111827;
  --muted: #4b5563;
  --border: #e5e7eb;
  --error: #b91c1c;
  --error-tint: #fef2f2;
  --error-border: #fecaca;
  --info-tint: #eff6ff;
  --radius: 8px;
  --radius-sm: 10px;
  --radius-xl: 16px;
}
.page.dark {
  --bg: #0f172a;
  --surface: #1e293b;
  --ink: #e2e8f0;
  --muted: #94a3b8;
  --border: #334155;
  --error: #f87171;
  --error-tint: #3a1f1f;
  --error-border: #7f1d1d;
  --info-tint: #1e3a5f;
  --primary: #3b82f6;
  --primary-dark: #2563eb;
}
.spinner { display: inline-block; width: 1rem; height: 1rem; border: 2px solid var(--border); border-top-color: var(--primary); border-radius: 50%; animation: rag-spin 0.8s linear infinite; }
@keyframes rag-spin { to { transform: rotate(360deg); } }
</style>