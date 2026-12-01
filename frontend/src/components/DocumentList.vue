<template>
  <div class="doc-list">
    <div v-if="store.documents.length === 0" class="empty-state">
      <p>No documents uploaded yet.</p>
    </div>

    <div v-for="doc in store.documents" :key="doc.id" class="doc-card">
      <div class="doc-icon" :class="getFileIconClass(doc.filename)">
        <span>{{ getFileExtension(doc.filename) }}</span>
      </div>

      <div class="doc-info">
        <h3 class="doc-name" :title="doc.filename">{{ doc.filename }}</h3>
        <div class="doc-meta">
          <span class="status-badge" :class="doc.status">
            <span v-if="doc.status === 'processing'" class="spinner"></span>
            {{ formatStatus(doc.status) }}
          </span>
          <span v-if="doc.chunks" class="chunk-count">{{ doc.chunks }} chunks</span>
        </div>
        <p
          v-if="doc.status === 'failed' && doc.error"
          class="doc-error"
          :title="doc.error"
        >{{ doc.error }}</p>
      </div>

      <button
        class="delete-btn"
        @click="confirmRemove(doc)"
        :disabled="doc.status === 'processing'"
        :aria-label="`Delete ${doc.filename}`"
      >
        <svg viewBox="0 0 24 24" width="15" height="15" fill="none" stroke="currentColor" stroke-width="2">
          <path d="M3 6h18M19 6v14a2 2 0 0 1-2 2H7a2 2 0 0 1-2-2V6m3 0V4a2 2 0 0 1 2-2h4a2 2 0 0 1 2 2v2"/>
        </svg>
      </button>
    </div>
  </div>
</template>

<script setup>
import { useDocumentsStore } from '../stores/documents'

const store = useDocumentsStore()

function getFileExtension(filename) {
  return filename.split('.').pop().toUpperCase()
}

function getFileIconClass(filename) {
  const ext = filename.split('.').pop().toLowerCase()
  if (ext === 'pdf') return 'pdf'
  if (['xlsx', 'xls'].includes(ext)) return 'excel'
  if (ext === 'csv') return 'csv'
  return 'default'
}

function formatStatus(status) {
  if (status === 'embedded') return 'Ready'
  if (status === 'processing') return 'Indexing...'
  if (status === 'failed') return 'Failed'
  return status
}

function confirmRemove(doc) {
  if (window.confirm(`Delete "${doc.filename}"? This removes its indexed chunks.`)) {
    store.remove(doc.id)
  }
}
</script>

<style scoped>
.doc-list {
  display: flex;
  flex-direction: column;
  gap: var(--sp-2);
  padding: var(--sp-3) var(--sp-3);
}

.empty-state {
  text-align: center;
  color: var(--muted);
  padding: var(--sp-5);
  font-size: 0.85rem;
}

.doc-card {
  display: flex;
  align-items: center;
  gap: var(--sp-3);
  background: var(--surface);
  border: 1px solid var(--border);
  border-radius: var(--radius);
  padding: var(--sp-3);
  transition: border-color var(--transition-fast), box-shadow var(--transition-fast), transform var(--transition-fast);
}

.doc-card:hover {
  border-color: var(--primary-200);
  box-shadow: var(--shadow-sm);
  transform: translateY(-1px);
}

.doc-icon {
  width: 36px;
  height: 36px;
  border-radius: var(--radius-sm);
  display: flex;
  align-items: center;
  justify-content: center;
  font-weight: 700;
  font-size: 0.65rem;
  color: white;
  flex-shrink: 0;
  letter-spacing: 0.02em;
}

.doc-icon.pdf { background: #dc2626; }
.doc-icon.excel { background: #059669; }
.doc-icon.csv { background: #d97706; }
.doc-icon.default { background: var(--muted); }

.doc-info {
  flex: 1;
  min-width: 0;
}

.doc-name {
  margin: 0;
  font-size: var(--text-sm);
  font-weight: 600;
  color: var(--ink);
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
  letter-spacing: -0.01em;
}

.doc-meta {
  display: flex;
  align-items: center;
  gap: var(--sp-2);
  margin-top: 4px;
  font-size: var(--text-xs);
  color: var(--muted);
}

.doc-error {
  margin: 3px 0 0;
  font-size: 0.7rem;
  color: var(--error);
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.status-badge {
  display: inline-flex;
  align-items: center;
  gap: 4px;
  padding: 2px 7px;
  border-radius: var(--radius-full);
  font-weight: 600;
  font-size: 0.7rem;
}

.status-badge.embedded { background: var(--success-bg); color: var(--success); }
.status-badge.processing { background: var(--warning-bg); color: var(--warning); }
.status-badge.failed { background: var(--error-bg); color: var(--error); }

.spinner {
  width: 7px;
  height: 7px;
  border: 2px solid currentColor;
  border-right-color: transparent;
  border-radius: 50%;
  animation: spin 1s linear infinite;
}

@keyframes spin {
  to { transform: rotate(360deg); }
}

.chunk-count {
  color: var(--muted);
}

.delete-btn {
  background: none;
  border: none;
  color: var(--muted);
  cursor: pointer;
  padding: 5px;
  border-radius: var(--radius-sm);
  display: inline-flex;
  align-items: center;
  justify-content: center;
  transition: color var(--transition-fast), background var(--transition-fast);
  flex-shrink: 0;
}

.delete-btn:hover:not(:disabled) {
  color: var(--error);
  background: var(--error-tint);
}

.delete-btn:focus-visible {
  outline: 2px solid var(--primary);
  outline-offset: 2px;
}

.delete-btn:disabled {
  opacity: 0.3;
  cursor: not-allowed;
}
</style>
