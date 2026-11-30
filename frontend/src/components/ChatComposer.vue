<template>
  <div class="composer">
    <div v-if="pending.length" class="files" aria-label="Files ready to upload">
      <span v-for="f in pending" :key="f.name + f.size" class="file">
        <span class="fname" :title="f.name">{{ f.name }}</span>
        <small>{{ formatSize(f.size) }}</small>
        <button type="button" :aria-label="`Remove ${f.name}`" @click="removePending(f)">×</button>
      </span>
    </div>
    <p v-if="notice" class="notice" role="alert">{{ notice }}</p>

    <form class="box" @submit.prevent="submit">
      <button type="button" class="attach" aria-label="Attach PDF, Excel or CSV files" title="Attach files" @click="pickFiles">
        <svg viewBox="0 0 24 24" width="18" height="18" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="m21.4 11.1-9.2 9.2a6 6 0 0 1-8.5-8.5l9.2-9.2a4 4 0 0 1 5.7 5.7l-9.2 9.2a2 2 0 0 1-2.8-2.8l8.5-8.5"/></svg>
      </button>
      <input ref="fileInput" type="file" :accept="ACCEPT" multiple hidden @change="onPick" />

      <textarea
        ref="field"
        v-model="question"
        rows="1"
        placeholder="Ask a question about your documents…"
        aria-label="Your question"
        @input="autosize"
        @keydown.enter.exact.prevent="submit"
      ></textarea>

      <div v-if="historyList.length" class="history" role="group" aria-label="Question history">
        <button
          v-for="h in historyList"
          :key="h.id"
          type="button"
          class="hist-item"
          @click="loadQuestion(h)"
        >
          {{ h.text.slice(0, 60) }}{{ h.text.length > 60 ? '…' : '' }}
        </button>
      </div>
      <button type="submit" class="send" :disabled="!canSend" aria-label="Send">
        <svg viewBox="0 0 24 24" width="18" height="18" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M12 19V5"/><path d="m5 12 7-7 7 7"/></svg>
      </button>
    </form>

    <div class="meta">
      <span>Enter to send, Shift+Enter for a new line</span>
      <label v-if="docs.documents.length" class="scope">
        Search in
        <select v-model="scope">
          <option value="">All documents</option>
          <option v-for="doc in docs.documents" :key="doc.id" :value="doc.id">{{ doc.filename }}</option>
        </select>
      </label>
    </div>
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
const scope = ref('')
const pending = ref([])
const notice = ref('')
const fileInput = ref(null)
const field = ref(null)

const canSend = computed(
  () => !chat.asking && !docs.uploading && (question.value.trim() !== '' || pending.value.length > 0),
)

const historyList = computed(() => {
  if (question.value.trim()) return []
  return chat.questionHistory.slice(-8).reverse()
})

watch(
  () => docs.documents.map((doc) => doc.id),
  (ids) => {
    if (scope.value && !ids.includes(scope.value)) scope.value = ''
  },
)

function loadQuestion(entry) {
  question.value = entry.text
  field.value?.focus()
}

function pickFiles() {
  fileInput.value?.click()
}

function onPick(event) {
  const chosen = Array.from(event.target.files || [])
  event.target.value = ''
  const { valid, errors } = validateFiles(chosen)
  for (const file of valid) {
    if (!pending.value.some((p) => p.name === file.name && p.size === file.size)) pending.value.push(file)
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

  const ready = docs.documents.some((d) => d.status === 'embedded')
  if (!ready) {
    notice.value = docs.documents.length
      ? 'Your documents are still being indexed. Send your question again when they show Ready.'
      : 'Add a document first, then ask your question.'
    return
  }

  await chat.ask(text, scope.value ? [scope.value] : null)
  question.value = ''
  await nextTick()
  autosize()
  field.value?.focus()
}
</script>

<style scoped>
.composer { padding: 0.5rem 1rem 0.75rem; border-top: 1px solid var(--border); background: var(--surface); }
.files { display: flex; flex-wrap: wrap; gap: 0.4rem; margin-bottom: 0.5rem; }
.file {
  display: inline-flex; align-items: center; gap: 0.4rem; padding: 0.2rem 0.3rem 0.2rem 0.6rem;
  border: 1px solid var(--border); border-radius: 0.5rem; background: var(--bg); font-size: 0.75rem;
}
.fname { max-width: 14rem; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
.file small { color: var(--muted); }
.file button { border: 0; background: none; color: var(--muted); font-size: 1rem; line-height: 1; cursor: pointer; padding: 0 0.25rem; }
.file button:hover { color: var(--error); }
.notice { margin: 0 0 0.5rem; font-size: 0.78rem; color: var(--error); }
.box {
  display: flex; align-items: flex-end; gap: 0.25rem; padding: 0.4rem;
  border: 1px solid var(--border); border-radius: var(--radius-xl); background: var(--bg);
}
.box:focus-within { border-color: var(--primary); box-shadow: 0 0 0 2px rgb(37 99 235 / 0.15); }
.attach, .send {
  display: inline-flex; align-items: center; justify-content: center; width: 2.25rem; height: 2.25rem;
  border: 0; border-radius: var(--radius-sm); flex-shrink: 0; cursor: pointer;
}
.attach { background: none; color: var(--muted); }
.attach:hover { color: var(--primary); background: var(--info-tint); }
.send { background: var(--primary); color: #fff; }
.send:disabled { opacity: 0.4; cursor: not-allowed; }
.attach:focus-visible, .send:focus-visible { outline: 2px solid var(--primary); outline-offset: 2px; }
textarea {
  flex: 1; min-width: 0; max-height: 160px; padding: 0.55rem 0.4rem; border: 0; outline: 0; resize: none;
  background: none; color: var(--ink); font: inherit; font-size: 0.9rem; line-height: 1.4;
}
textarea::placeholder { color: var(--muted); }
.meta { display: flex; flex-wrap: wrap; justify-content: space-between; align-items: center; gap: 0.4rem 0.75rem; margin-top: 0.4rem; font-size: 0.72rem; color: var(--muted); }
.scope { display: inline-flex; align-items: center; gap: 0.4rem; }
.scope select {
  max-width: 11rem; padding: 0.15rem 0.3rem; font: inherit; font-size: 0.72rem;
  color: var(--ink); background: var(--surface); border: 1px solid var(--border); border-radius: 0.35rem;
}

@media (max-width: 640px) { .meta > span { display: none; } .meta { justify-content: flex-end; } }
</style>