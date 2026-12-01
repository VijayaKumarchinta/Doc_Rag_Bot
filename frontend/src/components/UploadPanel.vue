<template>
  <div
    class="upload"
    :class="{ dragging, 'has-docs': store.documents.length }"
    @dragover.prevent="dragging = true"
    @dragleave.prevent.self="dragging = false"
    @drop.prevent="onDrop"
    :aria-busy="store.uploading || store.indexing"
    aria-labelledby="uploadTitle"
  >
    <h2 id="uploadTitle" class="upload-title">Upload documents</h2>
    <div v-if="store.documents.length" class="upload-summary">
      <span class="summary-count">{{ store.documents.length }}</span>
      <span class="summary-label">document{{ store.documents.length === 1 ? '' : 's' }}</span>
    </div>
    <button type="button" class="add" :disabled="store.uploading" @click="pick">
      <svg viewBox="0 0 24 24" width="15" height="15" fill="none" stroke="currentColor" stroke-width="2.5" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M12 5v14M5 12h14"/></svg>
      {{ store.documents.length ? 'Add more documents' : 'Add documents' }}
    </button>
    <p class="hint">Drag PDF, Excel, or CSV files here. Up to 25 MB each.</p>
    <input
      ref="fileInput"
      type="file"
      :accept="ACCEPT"
      multiple
      hidden
      aria-label="Select documents"
      @change="onPick"
    />
    <p v-if="store.uploading || store.indexing" class="status" role="status">
      <span class="spinner" aria-hidden="true"></span>{{ store.uploading ? 'Uploading…' : 'Indexing…' }}
    </p>
    <p v-if="error || store.error" class="err" role="alert">{{ error || store.error }}</p>
  </div>
</template>

<script setup>
import { ref } from 'vue'
import { useDocumentsStore } from '../stores/documents'
import { ACCEPT, validateFiles } from '../utils/files'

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
  try {
    await store.upload(valid)
  } catch (e) {
    error.value = (e && e.message) || 'Upload failed. Please try again.'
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
  display: flex;
  flex-direction: column;
  gap: var(--sp-2);
  margin: var(--sp-3);
  padding: var(--sp-4) var(--sp-4) var(--sp-3);
  border: 2px dashed var(--border);
  border-radius: var(--radius);
  background: transparent;
  transition: border-color var(--transition), background var(--transition), box-shadow var(--transition);
}

.upload.dragging {
  border-color: var(--primary);
  background: var(--primary-light);
  box-shadow: var(--shadow-focus);
}

.upload.has-docs {
  border-style: solid;
  border-color: var(--border);
}

.upload-title {
  margin: 0 0 var(--sp-2);
  font-size: var(--text-md);
  font-weight: 600;
  color: var(--ink);
  padding: 0 var(--sp-1);
  letter-spacing: -0.01em;
}

.upload-summary {
  position: absolute;
  top: var(--sp-3);
  right: var(--sp-3);
  display: inline-flex;
  align-items: center;
  gap: 4px;
  padding: 4px 8px;
  border-radius: var(--radius-sm);
  background: var(--surface);
  border: 1px solid var(--border);
  font-size: var(--text-xs);
  color: var(--muted);
  box-shadow: var(--shadow-sm);
}

.summary-count {
  font-weight: 700;
  color: var(--ink);
}

.summary-label {
  text-transform: lowercase;
}

.add {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  gap: var(--sp-2);
  padding: var(--sp-2) var(--sp-3);
  border: 0;
  border-radius: var(--radius);
  background: var(--primary);
  color: #fff;
  font: inherit;
  font-size: var(--text-md);
  font-weight: 600;
  cursor: pointer;
  transition: background var(--transition-fast), transform var(--transition-fast);
}

.add:hover:not(:disabled) {
  background: var(--primary-dark);
}

.add:active:not(:disabled) {
  transform: scale(0.97);
}

.add:disabled {
  opacity: 0.5;
  cursor: not-allowed;
}

.add:focus-visible {
  outline: 2px solid var(--primary);
  outline-offset: 2px;
}

.hint {
  margin: 0;
  font-size: var(--text-xs);
  color: var(--muted);
  text-align: center;
}

.status {
  display: flex;
  align-items: center;
  justify-content: center;
  gap: var(--sp-2);
  margin: 0;
  font-size: var(--text-sm);
  color: var(--muted);
}

.spinner {
  width: 12px;
  height: 12px;
  border: 2px solid var(--muted-200);
  border-top-color: var(--primary);
  border-radius: 50%;
  animation: spin 0.8s linear infinite;
}

@keyframes spin {
  to { transform: rotate(360deg); }
}

.err {
  margin: 0;
  font-size: var(--text-sm);
  color: var(--error);
  padding: var(--sp-2) var(--sp-3);
  background: var(--error-tint);
  border-radius: var(--radius-sm);
  border-left: 3px solid var(--error);
}
</style>