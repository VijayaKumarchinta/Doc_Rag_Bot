<template>
  <ul v-if="store.documents.length" class="list" aria-label="Uploaded documents">
    <li
      v-for="doc in store.documents"
      :key="doc.id"
      :class="{ highlighted: doc.id === highlightedId }"
    >
      <article class="info">
        <span class="name" :title="doc.filename">{{ doc.filename }}</span>
        <span class="meta">
          <span class="badge" :class="doc.status" role="status">
            <span v-if="busy(doc)" class="spinner" aria-hidden="true"></span>{{ label(doc) }}
          </span>
          <span class="type">{{ doc.file_type }}</span>
        </span>
        <span v-if="doc.status === 'failed' && doc.error" class="doc-error">{{ doc.error }}</span>
      </article>
      <button
        type="button"
        class="remove"
        :aria-label="`Remove ${doc.filename}`"
        @click="store.remove(doc.id)"
      >
        <svg viewBox="0 0 24 24" width="14" height="14" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M18 6 6 18"/><path d="m6 6 12 12"/></svg>
      </button>
    </li>
  </ul>
  <p v-else class="empty">No documents yet. Add a PDF, Excel or CSV file to start asking questions.</p>
</template>

<script setup>
import { useDocumentsStore } from '../stores/documents'

defineProps({ highlightedId: { type: [String, Number], default: null } })

const store = useDocumentsStore()
const busy = (doc) => doc.status === 'processing' || doc.status === 'pending'
const label = (doc) => (doc.status === 'embedded' ? 'Ready' : doc.status === 'failed' ? 'Failed' : 'Indexing')
</script>

<style scoped>
.list { list-style: none; margin: 0; padding: 0 0.75rem 0.75rem; display: flex; flex-direction: column; gap: 0.5rem; overflow-y: auto; }
li {
  display: flex; align-items: center; justify-content: space-between; gap: 0.5rem;
  padding: 0.5rem 0.6rem; border: 1px solid var(--border); border-radius: var(--radius-sm); background: var(--surface);
}
li.highlighted { border-color: var(--primary); background: var(--info-tint); }
.info { display: flex; flex-direction: column; gap: 0.15rem; min-width: 0; }
.name { font-size: 0.82rem; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
.meta { display: flex; align-items: center; gap: 0.4rem; font-size: 0.7rem; color: var(--muted); }
.type { text-transform: uppercase; }
.doc-error { font-size: 0.68rem; line-height: 1.35; color: var(--error); overflow-wrap: anywhere; }
.badge { display: inline-flex; align-items: center; gap: 0.3rem; padding: 0.05rem 0.4rem; border-radius: 0.35rem; font-size: 0.68rem; }
.badge.embedded { background: #dcfce7; color: #166534; }
.badge.processing, .badge.pending { background: #fef9c3; color: #854d0e; }
.badge.failed { background: #fee2e2; color: #991b1b; }
.spinner { width: 0.6rem; height: 0.6rem; border-width: 2px; }
.remove {
  display: inline-flex; padding: 0.35rem; border: 0; border-radius: 6px; background: none;
  color: var(--muted); cursor: pointer; flex-shrink: 0;
}
.remove:hover { color: var(--error); background: var(--error-tint); }
.remove:focus-visible { outline: 2px solid var(--primary); }
.empty { margin: 0 0.75rem; font-size: 0.8rem; color: var(--muted); }
</style>