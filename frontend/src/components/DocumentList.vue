<template>
  <ul v-if="store.documents.length" class="list">
    <li v-for="doc in store.documents" :key="doc.id">
      <article class="info">
        <span class="name">{{ doc.filename }}</span>
        <span class="meta">
          <span class="badge" :class="doc.status" role="status" :aria-label="doc.status + ' document'">{{ doc.status }}</span>
          {{ doc.file_type }}
        </span>
      </article>
      <button type="button" class="remove" @click="store.remove(doc.id)">Remove</button>
    </li>
  </ul>
  <p v-else class="muted">No files yet.</p>
</template>

<script setup>
import { useDocumentsStore } from '../stores/documents'

const store = useDocumentsStore()
</script>

<style scoped>
.list {
  list-style: none;
  padding: 0;
  margin: 1rem 0 0;
  display: flex;
  flex-direction: column;
  gap: 0.5rem;
}
.list li {
  display: flex;
  align-items: flex-start;
  justify-content: space-between;
  gap: 0.5rem;
  border: 1px solid #e5e7eb;
  border-radius: 0.4rem;
  padding: 0.5rem 0.6rem;
}
.info {
  display: flex;
  flex-direction: column;
  min-width: 0;
}
.name {
  font-size: 0.8rem;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}
.meta {
  display: flex;
  gap: 0.35rem;
  align-items: center;
  font-size: 0.7rem;
  color: #6b7280;
}
.badge {
  font-size: 0.65rem;
  padding: 0.05rem 0.35rem;
  border-radius: 0.35rem;
  text-transform: uppercase;
}
.badge.embedded {
  background: #dcfce7;
  color: #166534;
}
.badge.processing,
.badge.pending {
  background: #fef9c3;
  color: #854d0e;
}
.badge.failed {
  background: #fee2e2;
  color: #991b1b;
}
.remove {
  background: none;
  border: none;
  padding: 0;
  font-size: 0.72rem;
  color: #b91c1c;
  cursor: pointer;
}
.muted {
  color: #6b7280;
  font-size: 0.8rem;
}
</style>
