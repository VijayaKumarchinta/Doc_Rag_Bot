<template>
  <nav class="sessions" aria-label="Chat history">
    <p v-if="!sessions.length" class="empty">No chats yet. Ask a question to start one.</p>
    <template v-for="group in groups" :key="group.label">
      <p class="group">{{ group.label }}</p>
      <div
        v-for="s in group.items"
        :key="s.id"
        class="row"
        :class="{ active: s.id === activeId }"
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
          <button
            type="button"
            class="open"
            :title="s.title"
            :aria-current="s.id === activeId ? 'true' : undefined"
            @click="$emit('select', s.id)"
          >
            {{ s.title || 'Untitled' }}
          </button>
          <button type="button" class="act" :aria-label="`Rename ${s.title}`" @click="startRename(s)">
            <svg viewBox="0 0 24 24" width="14" height="14" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M12 20h9"/><path d="M16.5 3.5a2.1 2.1 0 0 1 3 3L7 19l-4 1 1-4z"/></svg>
          </button>
          <button type="button" class="act danger" :aria-label="`Delete ${s.title}`" @click="askDelete(s)">
            <svg viewBox="0 0 24 24" width="14" height="14" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M3 6h18"/><path d="M8 6V4a1 1 0 0 1 1-1h6a1 1 0 0 1 1 1v2"/><path d="M19 6v12a2 2 0 0 1-2 2H7a2 2 0 0 1-2-2V6"/></svg>
          </button>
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
  if (window.confirm(`Delete “${session.title}”? This removes it from your chat list.`)) {
    emit('remove', session.id)
  }
}
</script>

<style scoped>
.sessions { flex: 1; overflow-y: auto; padding: 0 0.5rem 0.75rem; }
.group { margin: 0.9rem 0.5rem 0.25rem; font-size: 0.72rem; color: var(--muted); }
.empty { margin: 0.75rem 0.5rem; font-size: 0.8rem; color: var(--muted); }
.row { display: flex; align-items: center; border-radius: var(--radius-sm); }
.row:hover { background: var(--border); }
.row.active { background: var(--info-tint); }
.open {
  flex: 1; min-width: 0; padding: 0.5rem 0.6rem; border: 0; background: none; text-align: left;
  font: inherit; font-size: 0.85rem; color: var(--ink); cursor: pointer;
  overflow: hidden; text-overflow: ellipsis; white-space: nowrap;
}
.row.active .open { font-weight: 600; color: var(--primary); }
.act {
  display: inline-flex; padding: 0.3rem; margin-right: 0.1rem; border: 0; border-radius: 6px;
  background: none; color: var(--muted); cursor: pointer; opacity: 0;
}
.row:hover .act, .row:focus-within .act, .row.active .act { opacity: 1; }
.act:hover { color: var(--ink); }
.act.danger:hover { color: var(--error); }
.rename {
  flex: 1; min-width: 0; margin: 0.2rem; padding: 0.3rem 0.5rem; font: inherit; font-size: 0.85rem;
  color: var(--ink); background: var(--surface); border: 1px solid var(--primary); border-radius: 6px;
}
.rename:focus { outline: 2px solid var(--primary); outline-offset: 2px; }
@media (hover: none) { .act { opacity: 1; } }
</style>