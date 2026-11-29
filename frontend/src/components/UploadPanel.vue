<template>
  <div class="upload">
    <div class="preview" aria-live="polite">
      <span
        v-for="file in previews"
        :key="file.name + file.size"
        class="preview-chip"
      >
        <span class="preview-name">{{ file.name }}</span>
        <button
          type="button"
          class="preview-remove"
          @click="removePreview(file.name)"
          aria-label="Remove {{ file.name }}"
        >×</button>
      </span>
    </div>
    <div class="dropzone-wrap" role="group" aria-label="Upload document">
      <label
        class="dropzone"
        :class="{ dragging }"
        @dragover.prevent="onDragover"
        @dragleave.prevent="dragging = false"
        @drop.prevent="onDrop"
      >
        <input
          ref="fileInput"
          type="file"
          accept=".pdf,.xlsx,.xls,.csv"
          multiple
          aria-label="Select documents"
          @change="onPick"
        />
        <svg viewBox="0 0 24 24" width="18" height="18" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M14 2H6a2 2 0 0 0-2 2v16a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V8z"/><path d="M14 2v6h6"/><path d="M12 18v-6"/><path d="M9 15l3-3 3 3"/></svg>
        <strong tabindex="0" role="button" @keydown="onFileLabelKeydown" @click="fileInput.value?.click()">Choose files</strong>
        <span aria-hidden="true">or drop PDF, Excel (.xlsx or .xls) or CSV here</span>
      </label>
    </div>
    <p v-if="store.uploading" class="muted">Uploading and indexing…</p>
    <p v-if="error" class="muted" role="alert">{{ error }}</p>
  </div>
</template>

<script setup>
import { ref } from 'vue'
import { useDocumentsStore } from '../stores/documents'

const MAX_BYTES = 25 * 1024 * 1024
const store = useDocumentsStore()
const dragging = ref(false)
const fileInput = ref(null)

// Files chosen but not yet uploaded, shown as removable preview chips above the
// dropzone so the user can discard a bad file before it hits the backend.
const previews = ref([])

function removePreview(name) {
  previews.value = previews.value.filter((f) => f.name !== name)
}

function invalidExtension(file) {
  const ext = '.' + file.name.split('.').pop().toLowerCase()
  return ![ '.pdf', '.xlsx', '.xls', '.csv' ].includes(ext)
}

function onDragover() {
  dragging.value = true
}

// Keyboard users reach the file picker through the visible Choose files label;
// keep the hidden input out of the tab order.
function onFileLabelKeydown(event) {
  if (event.key === 'Enter' || event.key === ' ' || event.key === 'Spacebar') {
    event.preventDefault()
    fileInput.value?.click()
  }
}

function onPick(event) {
  const chosen = Array.from(event.target.files || [])
  const accepted = []
  for (const file of chosen) {
    if (invalidExtension(file)) {
      store.setUploadError(`${file.name} is not a supported document type (.pdf, .xlsx, .xls, .csv).`)
      continue
    }
    if (file.size > MAX_BYTES) {
      store.setUploadError(`${file.name} exceeds the 25 MB limit.`)
      continue
    }
    accepted.push(file)
  }
  event.target.value = ''
  if (accepted.length) {
    store.upload(accepted)
  }
}

function onDrop(event) {
  dragging.value = false
  const chosen = Array.from(event.dataTransfer?.files || [])
  const accepted = []
  for (const file of chosen) {
    if (invalidExtension(file)) {
      store.setUploadError(`${file.name} is not a supported document type (.pdf, .xlsx, .xls, .csv).`)
      continue
    }
    if (file.size > MAX_BYTES) {
      store.setUploadError(`${file.name} exceeds the 25 MB limit.`)
      continue
    }
    accepted.push(file)
  }
  store.upload(accepted)
}
</script>

<style scoped>
.dropzone-wrap {
  display: flex;
  flex-direction: column;
  gap: 0.5rem;
}
.dropzone {
  display: flex;
  flex-direction: column;
  gap: 0.25rem;
  align-items: center;
  text-align: center;
  padding: 1rem;
  border: 1.5px dashed var(--border);
  border-radius: var(--radius-xl);
  cursor: pointer;
  font-size: 0.8rem;
  color: var(--muted);
  background: var(--bg);
  transition: border-color 0.15s ease, background 0.15s ease;
}
.dropzone svg {
  margin-bottom: 0.25rem;
  color: var(--muted);
}
.dropzone.dragging,
.dropzone:hover {
  border-color: var(--primary);
  background: var(--info-tint);
}
.dropzone strong {
  color: var(--ink);
}
.muted {
  color: var(--muted);
  font-size: 0.8rem;
}
</style>
