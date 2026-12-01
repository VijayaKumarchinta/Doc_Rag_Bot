<template>
  <nav class="sessions" aria-label="Chat history">
    <p v-if="!sessions.length" class="empty">
      <span class="empty-icon" aria-hidden="true">
        <svg viewBox="0 0 24 24" width="20" height="20" fill="none" stroke="currentColor" stroke-width="1.6" stroke-linecap="round" stroke-linejoin="round"><path d="M12 2L2 7l10 5 10-5-10-5z"/><path d="M2 12l10 5 10-5"/><path d="M2 17l10 5 10-5"/></svg>
      </span>
      No sessions yet. Ask a question to start one.
    </p>
    <template v-for="group in groups" :key="group.label">
      <p class="group">{{ group.label }}</p>
      <div
        v-for="s in group.items"
        :key="s.id"
        class="row"
        :class="{ active: s.id === activeId, hover: hoveredId === s.id }"
        @mouseenter="hoveredId = s.id"
        @mouseleave="hoveredId = null"
      >
        <input
          v-if="editingId === s.id"
          ref="editor"
          v-model="draft"
          class="rename"
          maxlength="80"
          aria-label="Chat name"
          @keydown.enter.prevent="commit(s.id)"
          @keydown.esc.prevent="editingId = null"
          @blur="commit(s.id)"
        />
        <template v-else>
          <div class="row-inner">
            <button
              type="button"
              class="open"
              :title="s.title || 'Untitled session'"
              :aria-current="s.id === activeId ? 'true' : undefined"
              @click="$emit('select', s.id)"
            >
              <span v-if="s.custom" class="custom-mark" aria-hidden="true">
                <svg viewBox="0 0 24 24" width="10" height="10" fill="none" stroke="currentColor" stroke-width="2.5" stroke-linecap="round" stroke-linejoin="round"><path d="M12 2L2 7l10 5 10-5-10-5z"/><path d="M2 12l10 5 10-5"/></svg>
              </span>
              <span>{{ s.title || 'Untitled session' }}</span>
            </button>
            <div class="row-actions">
              <button type="button" class="act" :aria-label="`Rename ${s.title || 'Untitled session'}`" @click="startRename(s)">
                <svg viewBox="0 0 24 24" width="13" height="13" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M12 20h9"/><path d="M16.5 3.5a2.1 2.1 0 0 1 3 3L7 19l-4 1 1-4z"/></svg>
              </button>
              <button type="button" class="act danger" :aria-label="`Delete ${s.title || 'Untitled session'}`" @click="askDelete(s)">
                <svg viewBox="0 0 24 24" width="13" height="13" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M3 6h18"/><path d="M8 6V4a1 1 0 0 1 1-1h6a1 1 0 0 1 1 1v2"/><path d="M19 6v12a2 2 0 0 1-2 2H7a2 2 0 0 1-2-2V6"/></svg>
              </button>
            </div>
          </div>
        </template>
      </div>
    </template>
  </nav>
</template>

<script setup>
import { computed, nextTick, ref } from 'vue'

const props = defineProps({
  sessions: { type: Array, required: true },
  activeId: { type: [String, Number], default: null },
})
const emit = defineEmits(['select', 'rename', 'remove'])

const editingId = ref(null)
const draft = ref('')
const editor = ref(null)
const hoveredId = ref(null)

const DAY = 24 * 60 * 60 * 1000
function label(time) {
  const age = Date.now() - time
  if (age < DAY) return 'Today'
  if (age < 2 * DAY) return 'Yesterday'
  if (age < 8 * DAY) return 'Previous 7 days'
  return 'Older'
}

const groups = computed(() => {
  const out = []
  const sorted = [...props.sessions].sort((a, b) => b.updated - a.updated)
  for (const s of sorted) {
    const name = label(s.updated)
    let group = out.find((g) => g.label === name)
    if (!group) out.push((group = { label: name, items: [] }))
    group.items.push(s)
  }
  return out
})

async function startRename(session) {
  editingId.value = session.id
  draft.value = session.title
  await nextTick()
  const el = Array.isArray(editor.value) ? editor.value[0] : editor.value
  el?.focus()
  el?.select()
}

function commit(id) {
  if (editingId.value !== id) return
  editingId.value = null
  emit('rename', id, draft.value)
}

function askDelete(session) {
  const title = session.title || 'Untitled session'
  if (window.confirm(`Delete “${title}”? This removes it from your chat history.`)) {
    emit('remove', session.id)
  }
}
</script>

<style scoped>
.sessions {
  flex: 1;
  overflow-y: auto;
  padding: var(--sp-2) var(--sp-3) var(--sp-3);
}

.group {
  margin: 0.9rem 0.5rem 0.25rem;
  font-size: var(--text-xs);
  color: var(--muted);
  font-weight: 600;
  letter-spacing: 0.06em;
  text-transform: uppercase;
}

.empty {
  margin: 1rem 0.5rem;
  font-size: var(--text-sm);
  color: var(--muted);
  display: flex;
  flex-direction: column;
  align-items: center;
  gap: var(--sp-2);
  text-align: center;
}

.empty-icon {
  color: var(--muted-200);
  opacity: 0.7;
}

.row {
  display: flex;
  align-items: stretch;
  border-radius: var(--radius);
  border: 1px solid transparent;
  transition: border-color var(--transition-fast), background var(--transition-fast), transform var(--transition-fast);
}

.row:hover, .row.hover {
  background: var(--surface-2);
  border-color: var(--border);
}

.row.active {
  background: var(--primary-light);
  border-color: var(--primary-200);
}

.row:hover {
  transform: translateX(2px);
}

.row-inner {
  display: flex;
  align-items: center;
  flex: 1;
  min-width: 0;
  padding: var(--sp-2) var(--sp-2);
}

.open {
  flex: 1;
  min-width: 0;
  padding: 0;
  border: 0;
  background: none;
  text-align: left;
  font: inherit;
  font-size: var(--text-md);
  color: var(--ink);
  cursor: pointer;
  display: inline-flex;
  align-items: center;
  gap: var(--sp-2);
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
  transition: color var(--transition-fast);
}

.open span:last-child {
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.row.active .open {
  font-weight: 600;
  color: var(--primary-dark);
}

.custom-mark {
  color: var(--primary);
  flex-shrink: 0;
}

.row-actions {
  display: inline-flex;
  align-items: center;
  gap: var(--sp-1);
  margin-left: var(--sp-1);
  opacity: 0;
  transition: opacity var(--transition-fast);
}

.row:hover .row-actions,
.row.hover .row-actions,
.row:focus-within .row-actions,
.row.active .row-actions {
  opacity: 1;
}

.act {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  width: 1.8rem;
  height: 1.8rem;
  padding: 0;
  border: 0;
  border-radius: var(--radius-sm);
  background: transparent;
  color: var(--muted);
  cursor: pointer;
  flex-shrink: 0;
  transition: color var(--transition-fast), background var(--transition-fast);
}

.act:hover {
  background: var(--surface-2);
  color: var(--ink);
}

.act.danger:hover {
  color: var(--error);
  background: var(--error-tint);
}

.act:focus-visible {
  outline: 2px solid var(--primary);
  outline-offset: 2px;
}

.rename {
  flex: 1;
  min-width: 0;
  margin: 0.2rem;
  padding: var(--sp-1) var(--sp-2);
  font: inherit;
  font-size: var(--text-md);
  color: var(--ink);
  background: var(--surface);
  border: 1px solid var(--primary);
  border-radius: var(--radius-sm);
  box-shadow: var(--shadow-focus);
}

.rename:focus {
  outline: none;
}

@media (hover: none) {
  .row-actions {
    opacity: 1;
  }
}
</style>