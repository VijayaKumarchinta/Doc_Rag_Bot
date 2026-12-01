<template>
  <div class="app-layout">
    <!-- Sidebar -->
    <aside class="sidebar" :class="{ open: sidebarOpen }">
      <div class="sidebar-header">
        <div class="brand">
          <svg viewBox="0 0 32 32" width="28" height="28" fill="none">
            <rect width="32" height="32" rx="8" fill="var(--primary)"/>
            <path d="M9 22l7-12 7 12" stroke="white" stroke-width="2.5" stroke-linecap="round" stroke-linejoin="round"/>
          </svg>
          <span class="brand-name">Chat</span>
        </div>
        <button @click="newChat" class="new-chat-btn" title="New chat">
          <svg viewBox="0 0 24 24" width="16" height="16" fill="none" stroke="currentColor" stroke-width="2.5" stroke-linecap="round"><path d="M12 5v14M5 12h14"/></svg>
        </button>
      </div>
      <SessionList
        :sessions="sessions"
        :active-id="chat.sessionId"
        @select="switchSession"
        @rename="sessionIndex.rename"
        @remove="removeSession"
      />
    </aside>

    <!-- Main Content -->
    <main class="main-content">
      <header class="top-bar">
        <button class="menu-toggle" @click="sidebarOpen = !sidebarOpen" aria-label="Toggle sidebar">
          <svg viewBox="0 0 24 24" width="20" height="20" fill="none" stroke="currentColor" stroke-width="2"><path d="M3 12h18M3 6h18M3 18h18"/></svg>
        </button>
        <div class="top-bar-center">
          <div class="brand-row">
            <h1 class="app-title">Document RAG</h1>
            <span class="session-dot" v-if="chat.sessionId" aria-hidden="true"></span>
          </div>
          <span class="top-sep" aria-hidden="true">·</span>
          <span class="top-meta">{{ docs.readyCount }} ready</span>
        </div>
        <button class="docs-toggle" @click="railOpen = !railOpen" :aria-expanded="railOpen">
          <svg viewBox="0 0 24 24" width="16" height="16" fill="none" stroke="currentColor" stroke-width="2"><path d="M14 2H6a2 2 0 0 0-2 2v16a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V8z"/><path d="M14 2v6h6"/></svg>
          <span class="docs-count">{{ docs.documents.length }}</span>
          <span class="docs-label">Docs</span>
        </button>
      </header>

      <div class="chat-area">
        <div class="messages-wrapper" ref="scrollBox">
          <div v-if="!chat.messages.length" class="welcome-screen">
            <div class="welcome-card">
              <div class="welcome-icon">
                <svg viewBox="0 0 24 24" width="44" height="44" fill="none" stroke="var(--primary)" stroke-width="1.4">
                  <path d="M12 2L2 7l10 5 10-5-10-5z"/>
                  <path d="M2 12l10 5 10-5"/>
                  <path d="M2 17l10 5 10-5"/>
                </svg>
              </div>
              <h2 class="welcome-title">How can I help you?</h2>
              <p class="welcome-sub">Upload PDFs, Excel, or CSV files and ask questions about their content.</p>
              <div class="welcome-tags">
                <span class="welcome-tag">PDF</span>
                <span class="welcome-tag">Excel</span>
                <span class="welcome-tag">CSV</span>
              </div>
              <div class="quick-actions">
                <button v-for="q in quickQuestions" :key="q" @click="chat.ask(q)" class="quick-chip">
                  <span class="quick-text">"{{ q }}"</span>
                </button>
              </div>
            </div>
          </div>

          <ChatMessage
            v-for="(msg, idx) in chat.messages"
            :key="idx"
            :message="msg"
          />

          <div v-if="chat.asking" class="typing-indicator" aria-label="Generating response">
            <span></span><span></span><span></span>
          </div>
        </div>

        <ChatComposer />
      </div>
    </main>

    <!-- Document Rail -->
    <aside class="document-rail" :class="{ open: railOpen }">
      <div class="rail-header">
        <div class="rail-brand">
          <svg viewBox="0 0 24 24" width="18" height="18" fill="none" stroke="currentColor" stroke-width="2"><path d="M14 2H6a2 2 0 0 0-2 2v16a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V8z"/><path d="M14 2v6h6"/></svg>
          <span>Documents</span>
        </div>
        <button @click="railOpen = false" class="close-rail" aria-label="Close documents panel">
          <svg viewBox="0 0 24 24" width="18" height="18" fill="none" stroke="currentColor" stroke-width="2.5"><path d="M18 6 6 18M6 6l12 12"/></svg>
        </button>
      </div>
      <UploadPanel />
      <DocumentList />
    </aside>

    <!-- Overlay for mobile -->
    <div v-if="sidebarOpen || railOpen" class="overlay" @click="sidebarOpen = false; railOpen = false"></div>
  </div>
</template>

<script setup>
import { ref, watch, nextTick, onMounted } from 'vue'
import ChatMessage from '../components/ChatMessage.vue'
import ChatComposer from '../components/ChatComposer.vue'
import DocumentList from '../components/DocumentList.vue'
import SessionList from '../components/SessionList.vue'
import UploadPanel from '../components/UploadPanel.vue'
import { useChatStore } from '../stores/chat'
import { useDocumentsStore } from '../stores/documents'
import { useSessionIndex } from '../composables/useSessionIndex'

const chat = useChatStore()
const docs = useDocumentsStore()
const sessionIndex = useSessionIndex(chat)
const sessions = sessionIndex.sessions
chat.setSessionIndex(sessionIndex)

const scrollBox = ref(null)
const uploadPanel = ref(null)
const sidebarOpen = ref(false)
const railOpen = ref(false)

const quickQuestions = [
  'Summarize the latest document',
  'What are the key financial figures?',
  'List all dates mentioned',
]

watch(() => chat.messages.length, () => {
  nextTick(() => {
    if (scrollBox.value) {
      scrollBox.value.scrollTop = scrollBox.value.scrollHeight
    }
  })
})

function newChat() {
  chat.clear()
  sidebarOpen.value = false
}

function switchSession(id) {
  chat.openSession(id)
  sidebarOpen.value = false
}

function removeSession(id) {
  if (chat.sessionId === id) chat.clear()
  sessionIndex.remove(id)
}

// Restore documents from the backend after a refresh so existing uploads
// are visible without re-uploading.
onMounted(() => {
  docs.refresh().catch(() => {})
})
</script>

<style scoped>
.app-layout {
  display: flex;
  height: 100vh;
  background: var(--bg);
  position: relative;
  z-index: 1;
}

/* ---- Sidebar ---- */
.sidebar {
  width: 272px;
  background: var(--surface);
  border-right: 1px solid var(--border);
  display: flex;
  flex-direction: column;
  transition: transform 0.3s cubic-bezier(0.4, 0, 0.2, 1);
  z-index: 20;
  box-shadow: 2px 0 12px -4px rgb(0 0 0 / 0.06);
}

@media (max-width: 768px) {
  .sidebar {
    position: fixed;
    left: 0;
    top: 0;
    bottom: 0;
    transform: translateX(-100%);
    box-shadow: var(--shadow-lg);
  }
  .sidebar.open {
    transform: translateX(0);
  }
}

.sidebar-header {
  padding: var(--sp-4) var(--sp-4);
  border-bottom: 1px solid var(--border);
  display: flex;
  align-items: center;
  justify-content: space-between;
  flex-shrink: 0;
}

.brand {
  display: flex;
  align-items: center;
  gap: var(--sp-2);
}

.brand-name {
  font-size: var(--text-md);
  font-weight: 600;
  color: var(--ink);
  letter-spacing: -0.01em;
}

.new-chat-btn {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  width: 2rem;
  height: 2rem;
  background: var(--primary);
  color: white;
  border: none;
  border-radius: var(--radius-full);
  cursor: pointer;
  transition: background var(--transition-fast), transform var(--transition-fast);
  flex-shrink: 0;
}

.new-chat-btn:hover {
  background: var(--primary-dark);
  transform: scale(1.05);
}

.new-chat-btn:active {
  transform: scale(0.97);
}

.new-chat-btn:focus-visible {
  outline: 2px solid var(--primary);
  outline-offset: 2px;
}

/* ---- Main area ---- */
.main-content {
  flex: 1;
  display: flex;
  flex-direction: column;
  min-width: 0;
  background: var(--bg);
}

.top-bar {
  height: 56px;
  background: var(--surface);
  border-bottom: 1px solid var(--border);
  display: flex;
  align-items: center;
  padding: 0 var(--sp-4);
  gap: var(--sp-3);
  flex-shrink: 0;
}

.top-bar-center {
  display: flex;
  align-items: center;
  gap: var(--sp-2);
  flex: 1;
  justify-content: center;
}

.brand-row {
  display: flex;
  align-items: center;
  gap: var(--sp-2);
}

.app-title {
  margin: 0;
  font-size: var(--text-lg);
  font-weight: 700;
  color: var(--ink);
  letter-spacing: -0.025em;
}

.session-dot {
  width: 6px;
  height: 6px;
  border-radius: 50%;
  background: var(--primary);
  opacity: 0.7;
  animation: pulse-dot 2s ease-in-out infinite;
}

@keyframes pulse-dot {
  0%, 100% { opacity: 0.7; transform: scale(1); }
  50% { opacity: 1; transform: scale(1.15); }
}

.top-sep {
  color: var(--muted-200);
  font-size: var(--text-md);
}

.top-meta {
  font-size: var(--text-xs);
  color: var(--muted);
  font-weight: 600;
  padding: 3px 9px;
  background: var(--surface-2);
  border-radius: var(--radius-full);
  letter-spacing: 0.02em;
}

.menu-toggle, .docs-toggle {
  background: none;
  border: none;
  cursor: pointer;
  color: var(--ink-secondary);
  padding: 6px;
  border-radius: var(--radius-sm);
  display: inline-flex;
  align-items: center;
  gap: var(--sp-1);
  transition: background var(--transition-fast), color var(--transition-fast);
}

.menu-toggle:hover, .docs-toggle:hover {
  background: var(--surface-hover);
  color: var(--ink);
}

.menu-toggle:focus-visible, .docs-toggle:focus-visible {
  outline: 2px solid var(--primary);
  outline-offset: 2px;
}

.docs-toggle {
  font-size: 0.85rem;
}

.docs-count {
  font-weight: 600;
  color: var(--ink);
  min-width: 1em;
  text-align: center;
}

.docs-label {
  color: var(--muted);
  font-weight: 500;
}

/* ---- Chat area ---- */
.chat-area {
  flex: 1;
  display: flex;
  flex-direction: column;
  position: relative;
  min-height: 0;
}

.messages-wrapper {
  flex: 1;
  overflow-y: auto;
  padding: var(--sp-5) var(--sp-5);
  scroll-behavior: smooth;
}

/* ---- Welcome state ---- */
.welcome-screen {
  display: flex;
  justify-content: center;
  align-items: center;
  height: 100%;
  padding: var(--sp-6);
}

.welcome-card {
  text-align: center;
  max-width: 460px;
  padding: var(--sp-6) var(--sp-5);
}

.welcome-icon {
  margin: 0 auto var(--sp-4);
  opacity: 0.85;
  color: var(--primary);
}

.welcome-title {
  margin: 0 0 var(--sp-2);
  font-size: var(--text-2xl);
  font-weight: 600;
  color: var(--ink);
  letter-spacing: -0.025em;
  line-height: 1.2;
}

.welcome-sub {
  margin: 0 0 var(--sp-4);
  color: var(--ink-secondary);
  font-size: var(--text-md);
  line-height: 1.6;
}

.welcome-tags {
  display: flex;
  justify-content: center;
  gap: var(--sp-2);
  margin-bottom: var(--sp-5);
}

.welcome-tag {
  font-size: var(--text-xs);
  color: var(--muted);
  background: var(--surface);
  border: 1px solid var(--border);
  padding: 4px 12px;
  border-radius: var(--radius-full);
  font-weight: 500;
  text-transform: uppercase;
  letter-spacing: 0.05em;
}

.welcome-tag:first-child {
  color: var(--file-pdf);
  border-color: var(--file-pdf);
  background: rgba(220, 38, 38, 0.07);
}

.welcome-tag:nth-child(2) {
  color: var(--file-excel);
  border-color: var(--file-excel);
  background: rgba(5, 150, 105, 0.07);
}

.welcome-tag:nth-child(3) {
  color: var(--file-csv);
  border-color: var(--file-csv);
  background: rgba(217, 119, 6, 0.07);
}

.quick-actions {
  display: flex;
  flex-wrap: wrap;
  gap: var(--sp-2);
  justify-content: center;
}

.quick-chip {
  background: var(--surface);
  border: 1px solid var(--border);
  padding: 9px 18px;
  border-radius: var(--radius-full);
  font-size: var(--text-sm);
  color: var(--ink-secondary);
  cursor: pointer;
  transition: border-color var(--transition-fast), color var(--transition-fast), background var(--transition-fast), transform var(--transition-fast);
  font-family: inherit;
  font-weight: 500;
}

.quick-chip:hover {
  border-color: var(--primary);
  color: var(--primary);
  background: var(--primary-light);
  transform: translateY(-1px);
}

.quick-chip:active {
  transform: translateY(0);
}

/* ---- Typing indicator ---- */
.typing-indicator {
  display: flex;
  gap: 5px;
  padding: var(--sp-4);
  justify-content: center;
  align-items: center;
}

.typing-indicator span {
  width: 8px;
  height: 8px;
  background: var(--muted);
  border-radius: 50%;
  animation: bounce 1.4s infinite ease-in-out both;
}

.typing-indicator span:nth-child(1) { animation-delay: -0.32s; }
.typing-indicator span:nth-child(2) { animation-delay: -0.16s; }

@keyframes bounce {
  0%, 80%, 100% { transform: scale(0); opacity: 0.4; }
  40% { transform: scale(1); opacity: 1; }
}

/* ---- Document Rail ---- */
.document-rail {
  width: 300px;
  background: var(--surface);
  border-left: 1px solid var(--border);
  display: flex;
  flex-direction: column;
  transition: transform 0.3s cubic-bezier(0.4, 0, 0.2, 1);
  z-index: 15;
  box-shadow: -2px 0 12px -4px rgb(0 0 0 / 0.06);
  overflow: hidden;
}

@media (max-width: 1024px) {
  .document-rail {
    position: fixed;
    right: 0;
    top: 0;
    bottom: 0;
    transform: translateX(100%);
    box-shadow: var(--shadow-lg);
  }
  .document-rail.open {
    transform: translateX(0);
  }
}

.rail-header {
  padding: var(--sp-3) var(--sp-4);
  border-bottom: 1px solid var(--border);
  display: flex;
  align-items: center;
  justify-content: space-between;
  flex-shrink: 0;
}

.rail-brand {
  display: flex;
  align-items: center;
  gap: var(--sp-2);
  font-size: var(--text-sm);
  font-weight: 600;
  color: var(--ink);
}

.close-rail {
  background: none;
  border: none;
  cursor: pointer;
  color: var(--muted);
  padding: 4px;
  border-radius: var(--radius-sm);
  display: inline-flex;
  align-items: center;
  justify-content: center;
  transition: color var(--transition-fast), background var(--transition-fast);
}

.close-rail:hover {
  color: var(--ink);
  background: var(--surface-hover);
}

.close-rail:focus-visible {
  outline: 2px solid var(--primary);
  outline-offset: 2px;
}

.overlay {
  position: fixed;
  inset: 0;
  background: rgba(26, 26, 46, 0.4);
  z-index: 10;
  backdrop-filter: blur(2px);
}
</style>
