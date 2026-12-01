<template>
  <div class="composer">
    <Transition name="file">
      <div v-if="pending.length" class="files" aria-label="Files ready to upload">
        <span v-for="f in pending" :key="f.name + f.size" class="file">
          <svg class="file-icon" viewBox="0 0 24 24" width="13" height="13" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M4 6h16M4 12h16M4 18h12"/></svg>
          <span class="fname" :title="f.name">{{ f.name }}</span>
          <small>{{ formatSize(f.size) }}</small>
          <button type="button" :aria-label="`Remove ${f.name}`" @click="removePending(f)">
            <svg viewBox="0 0 24 24" width="12" height="12" fill="none" stroke="currentColor" stroke-width="2.5" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M18 6 6 18"/><path d="m6 6 12 12"/></svg>
          </button>
        </span>
      </div>
    </Transition>
    <p v-if="notice" class="notice" role="alert">{{ notice }}</p>

    <div v-if="readyCount > 0" class="scope" :class="{ 'has-scope': selectedDoc }">
      <label for="scopeSelect" class="scope-label">Search within</label>
      <div class="scope-select">
        <select
          id="scopeSelect"
          v-model="scope"
          aria-label="Search within"
          :aria-describedby="selectedDoc ? 'scopeDesc' : undefined"
        >
          <option value="">All documents</option>
          <option
            v-for="doc in readyDocs"
            :key="doc.id"
            :value="doc.id"
          >{{ doc.filename }}</option>
        </select>
        <svg class="scope-chev" viewBox="0 0 24 24" width="12" height="12" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="m6 9 6 6 6-6"/></svg>
      </div>
      <span v-if="selectedDoc" class="scope-tag" id="scopeDesc">
        <svg viewBox="0 0 24 24" width="11" height="11" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M14 2H6a2 2 0 0 0-2 2v16a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V8z"/><path d="M14 2v6h6"/></svg>
        Focusing on {{ selectedDoc.filename }}
      </span>
    </div>

    <form class="box" @submit.prevent="submit">
      <!-- Attach button with visual separation -->
      <div class="attach-wrap">
        <button type="button" class="attach" aria-label="Attach PDFs, Excel, or CSV files" title="Attach files" @click="pickFiles" :disabled="docs.uploading">
          <svg viewBox="0 0 24 24" width="17" height="17" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="m21.4 11.1-9.2 9.2a6 6 0 0 1-8.5-8.5l9.2-9.2a4 4 0 0 1 5.7 5.7l-9.2 9.2a2 2 0 0 1-2.8-2.8l8.5-8.5"/></svg>
          <span v-if="docs.uploading" class="attach-status">Uploading…</span>
        </button>
        <input ref="fileInput" type="file" :accept="ACCEPT" multiple hidden @change="onPick" />
      </div>

      <!-- Text input area with clear placeholder separation -->
      <div class="input-wrap" :class="{ 'has-text': question.length }">
        <label :for="fieldId" class="sr-only">Your question</label>
        <textarea
          ref="field"
          :id="fieldId"
          v-model="question"
          rows="1"
          placeholder="Ask a question about your documents…"
          aria-label="Your question"
          @input="autosize"
          @keydown.enter.exact.prevent="submit"
        ></textarea>
      </div>

      <!-- Send button with visual separation -->
      <div class="send-wrap">
        <button type="submit" class="send" :disabled="!canSend" aria-label="Send message">
          <svg viewBox="0 0 24 24" width="18" height="18" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M12 19V5"/><path d="m5 12 7-7 7 7"/></svg>
        </button>
      </div>
    </form>
  </div>
</template>

<script setup>
import { computed, nextTick, ref, watch } from 'vue'
import { useChatStore } from '../stores/chat'
import { useDocumentsStore } from '../stores/documents'
import { ACCEPT, formatSize, validateFiles } from '../utils/files'

const chat = useChatStore()
const docs = useDocumentsStore()

const question = ref('')
const pending = ref([])
const notice = ref('')
const fileInput = ref(null)
const field = ref(null)
const fieldId = ref('question-' + Math.random().toString(36).slice(2, 9))
const scope = ref('')

// Pinia setup-stores unwrap refs: docs.readyDocIds is the array, not a ref.
const readyDocIds = computed(() => docs.readyDocIds ?? [])
const readyCount = computed(() => readyDocIds.value.length)
const readyDocs = computed(() =>
  docs.documents.filter((d) => readyDocIds.value.includes(d.id)),
)

const selectedDoc = computed(() => {
  if (!scope.value) return null
  return docs.documents.find((d) => String(d.id) === String(scope.value)) || null
})

const canSend = computed(
  () => !chat.asking && !docs.uploading && (question.value.trim() !== '' || pending.value.length > 0),
)

watch(
  readyDocIds,
  (ids) => {
    if (scope.value && !ids.includes(scope.value)) scope.value = ''
  },
  { immediate: true },
)

function pickFiles() {
  fileInput.value?.click()
}

function onPick(event) {
  const chosen = Array.from(event.target.files || [])
  event.target.value = ''
  const { valid, errors } = validateFiles(chosen)
  for (const file of valid) {
    if (!pending.value.some((p) => p.name === file.name && p.size === file.size)) {
      pending.value.push(file)
    }
  }
  notice.value = errors.join(' ')
}

function removePending(file) {
  pending.value = pending.value.filter((p) => p !== file)
}

function autosize() {
  const el = field.value
  if (!el) return
  el.style.height = 'auto'
  el.style.height = Math.min(el.scrollHeight, 160) + 'px'
}

async function submit() {
  if (!canSend.value) return
  const text = question.value.trim()
  const files = pending.value.slice()
  notice.value = ''

  if (files.length) {
    try {
      await docs.upload(files)
      pending.value = []
    } catch (e) {
      notice.value = (e && e.message) || 'Upload failed. Your files are still attached, try again.'
      return
    }
  }
  if (!text) return

  const hasReadyDoc = docs.documents.some((d) => d.status === 'embedded')
  // Blocking the request here is only correct when the question needs documents
  // but none are ready yet. Conversational / small-talk and unanswerable questions
  // are handled by the backend without retrieval, so they should pass through even
  // when there are no embedded documents.
  if (!hasReadyDoc) {
    notice.value = 'Add a document first, then ask your question.'
    return
  }

  await chat.askWithScope(text, scope.value ? [scope.value] : null)
  question.value = ''
  await nextTick()
  autosize()
  field.value?.focus()
}
</script>

<style scoped>
.composer {
  padding: var(--sp-4) var(--sp-5) var(--sp-4);
  background: var(--surface);
  border-top: 1px solid var(--border);
}

.files {
  display: flex;
  flex-wrap: wrap;
  gap: var(--sp-2);
  margin-bottom: var(--sp-3);
}

.file {
  display: inline-flex;
  align-items: center;
  gap: var(--sp-2);
  padding: 6px 10px 6px 12px;
  border: 1px solid var(--border);
  border-radius: var(--radius);
  background: var(--surface-2);
  font-size: var(--text-sm);
  animation: file-in 250ms var(--ease-spring);
}

.file-icon {
  color: var(--muted);
  flex-shrink: 0;
}

.fname {
  max-width: 14rem;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
  color: var(--ink);
  font-weight: 500;
}

.file small {
  color: var(--muted);
  font-size: var(--text-xs);
}

.file button {
  border: 0;
  background: none;
  color: var(--muted);
  cursor: pointer;
  padding: 2px;
  border-radius: 6px;
  display: inline-flex;
  align-items: center;
  justify-content: center;
  transition: color var(--transition-fast), background var(--transition-fast);
}

.file button:hover {
  color: var(--error);
  background: var(--error-tint);
}

.file-enter-active, .file-leave-active {
  transition: opacity 200ms ease, transform 200ms var(--ease-spring);
}

.file-enter-from, .file-leave-to {
  opacity: 0;
  transform: translateY(-4px);
}

.notice {
  margin: 0 0 var(--sp-3);
  font-size: var(--text-sm);
  color: var(--error);
  padding: var(--sp-2) var(--sp-3);
  background: var(--error-tint);
  border-radius: var(--radius-sm);
  border-left: 3px solid var(--error);
}

/* ---- Composer input box ---- */
.box {
  display: flex;
  align-items: flex-end;
  gap: 0;
  padding: 0;
  border: 1px solid var(--border);
  border-radius: var(--radius-xl);
  background: var(--bg);
  transition: border-color var(--transition), box-shadow var(--transition);
}

.box:focus-within {
  border-color: var(--primary);
  box-shadow: var(--shadow-focus);
  background: var(--surface);
}

/* Visual separators between the three zones */
.attach-wrap {
  padding: 0 var(--sp-2) 0 0;
  border-right: 1px solid var(--border);
}

.input-wrap {
  flex: 1;
  min-width: 0;
  padding: var(--sp-2) 0;
  border-right: 1px solid var(--border);
  transition: background var(--transition-fast);
}

.input-wrap.has-text {
  background: var(--surface);
  border-radius: 0;
}

.send-wrap {
  padding: 0 var(--sp-2);
}

.attach {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  width: 2.6rem;
  height: 2.6rem;
  padding: 0;
  border: 0;
  border-radius: var(--radius);
  background: transparent;
  color: var(--muted);
  cursor: pointer;
  flex-shrink: 0;
  transition: color var(--transition-fast), background var(--transition-fast);
}

.attach:hover:not(:disabled) {
  color: var(--primary);
  background: var(--primary-light);
}

.attach:disabled {
  opacity: 0.4;
  cursor: not-allowed;
}

.attach:focus-visible {
  outline: 2px solid var(--primary);
  outline-offset: 2px;
}

.attach-status {
  position: absolute;
  inset: 0;
  display: flex;
  align-items: center;
  justify-content: center;
  font-size: 0.6rem;
  color: var(--muted);
  letter-spacing: 0.05em;
  text-transform: uppercase;
  pointer-events: none;
}

.attach:disabled .attach-status {
  display: flex;
}

.attach:not(:disabled) .attach-status {
  display: none;
}

.send {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  width: 2.6rem;
  height: 2.6rem;
  border: 0;
  border-radius: var(--radius);
  background: var(--primary);
  color: #fff;
  cursor: pointer;
  flex-shrink: 0;
  transition: background var(--transition-fast), transform var(--transition-fast);
}

.send:hover:not(:disabled) {
  background: var(--primary-dark);
}

.send:active:not(:disabled) {
  transform: scale(0.95);
}

.send:disabled {
  opacity: 0.4;
  cursor: not-allowed;
}

.send:focus-visible {
  outline: 2px solid var(--primary);
  outline-offset: 2px;
}

textarea {
  width: 100%;
  padding: var(--sp-2) var(--sp-3);
  padding-top: var(--sp-3);
  border: 0;
  outline: 0;
  resize: none;
  background: transparent;
  color: var(--ink);
  font: inherit;
  font-size: var(--text-md);
  line-height: 1.55;
  font-weight: 450;
}

textarea::placeholder {
  color: var(--muted);
  font-weight: 400;
  font-size: 0.92em;
}

.sr-only {
  position: absolute;
  width: 1px;
  height: 1px;
  padding: 0;
  margin: -1px;
  overflow: hidden;
  clip: rect(0, 0, 0, 0);
  white-space: nowrap;
  border: 0;
}

/* ---- Scope selector ---- */
.scope {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: var(--sp-2);
  margin-top: var(--sp-3);
  padding: var(--sp-2) var(--sp-3);
  border: 1px solid var(--border);
  border-radius: var(--radius);
  background: var(--surface-2);
  transition: border-color var(--transition), background var(--transition);
}

.scope.has-scope {
  border-color: var(--primary-200);
  background: var(--primary-light);
}

.scope-label {
  font-size: var(--text-xs);
  color: var(--muted);
  font-weight: 600;
  letter-spacing: 0.05em;
  text-transform: uppercase;
}

.scope-select {
  position: relative;
  display: inline-flex;
  align-items: center;
}

.scope select {
  max-width: 14rem;
  padding: var(--sp-1) var(--sp-3);
  padding-right: var(--sp-6);
  font: inherit;
  font-size: var(--text-sm);
  color: var(--ink);
  background: var(--surface);
  border: 1px solid var(--border);
  border-radius: var(--radius-sm);
  appearance: none;
  cursor: pointer;
  transition: border-color var(--transition), box-shadow var(--transition);
}

.scope select:focus {
  border-color: var(--primary);
  box-shadow: var(--shadow-focus);
  outline: none;
}

.scope select:disabled {
  opacity: 0.5;
  cursor: not-allowed;
}

.scope-chev {
  position: absolute;
  inset: 0;
  display: flex;
  align-items: center;
  justify-content: center;
  pointer-events: none;
  color: var(--muted);
}

.scope-tag {
  display: inline-flex;
  align-items: center;
  gap: var(--sp-1);
  font-size: var(--text-xs);
  color: var(--primary-dark);
  font-weight: 600;
  padding: 4px 8px;
  border-radius: var(--radius-sm);
  background: var(--surface);
  border: 1px solid var(--primary-200);
  animation: tag-in 220ms var(--ease-spring);
}

.scope-tag svg {
  color: var(--primary);
}

@keyframes tag-in {
  0% { opacity: 0; transform: translateY(-2px); }
  100% { opacity: 1; transform: translateY(0); }
}

@media (max-width: 640px) {
  .composer {
    padding: var(--sp-4) var(--sp-3) var(--sp-4);
  }
}
</style>