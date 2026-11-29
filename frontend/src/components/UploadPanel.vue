<template>
  <div
    class="upload"
    :class="{ dragging }"
    @dragover.prevent="dragging = true"
    @dragleave.prevent.self="dragging = false"
    @drop.prevent="onDrop"
  >
    <button type="button" class="add" :disabled="store.uploading" @click="pick">
      <svg viewBox="0 0 24 24" width="16" height="16" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><line x1="12" y1="5" x2="12" y2="19"/><line x1="5" y1="12" x2="19" y2="12"/></svg>
      Add documents
    </button>
    <p class="hint">or drop PDF, Excel or CSV files here. 25 MB max each.</p>
    <input
      ref="fileInput"
      type="file"
      :accept="ACCEPT"
      multiple
      hidden
      aria-label="Select documents"
      @change="onPick"
    />
    <p v-if="store.uploading" class="status" role="status">
      <span class="spinner" aria-hidden="true"></span>{{ store.polling ? 'Uploaded. Indexing…' : 'Uploading and indexing…' }}
    </p>
    <p v-if="error" class="err" role="alert">{{ error }}</p>
  </div>
</template>

<script setup>
import { ref } from 'vue'
import { useDocumentsStore } from '../stores/documents'
import { ACCEPT, validateFiles } from '../utils/files'

const emit = defineEmits(['upload-started', 'upload-finished', 'upload-error'])
const store = useDocumentsStore()
const dragging = ref(false)
const error = ref('')
const fileInput = ref(null)

function pick() {
  fileInput.value?.click()
}

async function handle(files) {
  const { valid, errors } = validateFiles(files)
  error.value = errors.join(' ')
  if (!valid.length) return
  emit('upload-started')
  try {
    await store.upload(valid)
  } catch (e) {
    error.value = (e && e.message) || 'Upload failed. Please try again.'
    emit('upload-error', error.value)
  } finally {
    emit('upload-finished')
  }
}

function onPick(event) {
  const files = Array.from(event.target.files || [])
  event.target.value = ''
  if (files.length) handle(files)
}

function onDrop(event) {
  dragging.value = false
  const files = Array.from(event.dataTransfer?.files || [])
  if (files.length) handle(files)
}

defineExpose({ pick })
</script>

<style scoped>
.upload {
  display: flex; flex-direction: column; gap: 0.5rem; margin: 0.75rem;
  padding: 0.75rem; border: 1px dashed var(--border); border-radius: var(--radius-sm);
}
.upload.dragging { border-color: var(--primary); background: var(--info-tint); }
.add {
  display: inline-flex; align-items: center; justify-content: center; gap: 0.4rem;
  padding: 0.55rem 0.75rem; border: 0; border-radius: var(--radius-sm);
  background: var(--primary); color: #fff; font: inherit; font-size: 0.85rem; font-weight: 500; cursor: pointer;
}
.add:hover:not(:disabled) { background: var(--primary-dark); }
.add:disabled { opacity: 0.55; cursor: not-allowed; }
.add:focus-visible { outline: 2px solid var(--primary); outline-offset: 2px; }
.hint, .status { margin: 0; font-size: 0.75rem; color: var(--muted); text-align: center; }
.status { display: flex; align-items: center; justify-content: center; gap: 0.4rem; }
.err { margin: 0; font-size: 0.75rem; color: var(--error); }
</style>