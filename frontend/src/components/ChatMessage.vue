<template>
  <div class="message" :class="actorClass">
    <p class="bubble">{{ displayText }}</p>

    <div v-if="canEdit" class="commands" role="group" aria-label="Question commands">
      <button
        type="button"
        class="cmd-edit"
        @click="openEdit()"
        :aria-label="'Edit question: ' + editText"
      >
        <svg viewBox="0 0 16 16" width="13" height="13" fill="none" stroke="currentColor" stroke-width="1.6" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M4 2h5"/><path d="M4 8h4"/><path d="M4 14h4"/><circle cx="12" cy="2" r="1" fill="currentColor" stroke="none"/><circle cx="12" cy="8" r="1" fill="currentColor" stroke="none"/><circle cx="12" cy="14" r="1" fill="currentColor" stroke="none"/></svg>
      </button>
      <button
        type="button"
        class="cmd-again"
        @click="regenerate()"
        :aria-label="'Regenerate answer'"
      >
        <svg viewBox="0 0 16 16" width="13" height="13" fill="none" stroke="currentColor" stroke-width="1.6" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M6 3v5"/><path d="M6 9h4"/><path d="M4 13l4-4"/><path d="M12 13l-4-4"/></svg>
      </button>
    </div>

    <div v-if="editOpen" class="edit-bar" role="group" aria-label="Edit question">
      <textarea
        ref="editField"
        v-model="editText"
        rows="1"
        autofocus
        @input="autosizeEdit"
        @keydown.enter.exact="saveEdit()"
        @keydown.esc="cancelEdit()"
      ></textarea>
      <button type="button" class="edit-send" @click="saveEdit()" aria-label="Save edit">Send</button>
      <button type="button" class="edit-cancel" @click="cancelEdit()" aria-label="Cancel edit">Cancel</button>
    </div>

    <div v-if="message.citations && message.citations.length" class="citations" role="group" aria-label="Answer sources">
      <span class="label">Sources</span>
      <button
        v-for="(citation, i) in message.citations"
        :key="i"
        type="button"
        class="cite"
        :class="{ active: citation === message.openCitation }"
        :aria-pressed="citation === message.openCitation"
        @click="chat.toggleCitation(message, citation)"
      >
        {{ citation.label || 'Source ' + (i + 1) }}
      </button>
    </div>

    <p v-if="message.openCitation" class="snippet" aria-live="polite">
      {{ message.openCitation.snippet }}
    </p>
  </div>
</template>

<script setup>
import { computed, nextTick, ref } from 'vue'
import { useChatStore } from '../stores/chat'

const props = defineProps({
  message: { type: Object, required: true },
})

const chat = useChatStore()

const actorClass = computed(() => (props.message.role === 'user' ? 'user' : 'assistant'))
const displayText = computed(() => props.message.text ?? '')

const questionIndex = computed(() => {
  const history = chat.questionHistory
  if (!Array.isArray(history)) return -1
  return history.findIndex((q) => q?.text === displayText.value)
})

const record = computed(() => chat.questionHistory?.[questionIndex.value] ?? null)
const canEdit = computed(() => Boolean(record.value) && !record.value.inFlight)

const editOpen = ref(false)
const editText = ref('')
const editField = ref(null)

async function openEdit() {
  if (!record.value) return
  editText.value = record.value.text
  editOpen.value = true
  await nextTick()
  editField.value?.focus()
  autosizeEdit()
}

function autosizeEdit() {
  const el = editField.value
  if (!el) return
  el.style.height = 'auto'
  el.style.height = Math.min(el.scrollHeight, 120) + 'px'
}

function saveEdit() {
  editOpen.value = false
  const idx = questionIndex.value
  if (idx >= 0) chat.editQuestion(idx, editText.value)
}

function cancelEdit() {
  editOpen.value = false
  editText.value = ''
}

function regenerate() {
  const idx = questionIndex.value
  if (idx >= 0) chat.editQuestion(idx, chat.questionHistory[idx].text)
}
</script>

<style scoped>
.message { display: flex; flex-direction: column; gap: 0.35rem; max-width: min(46rem, 100%); }
.message.user { align-self: flex-end; align-items: flex-end; }
.bubble {
  margin: 0; padding: 0.6rem 0.85rem; border-radius: 0.75rem; font-size: 0.9rem;
  line-height: 1.55; white-space: pre-wrap; overflow-wrap: anywhere;
}
.user .bubble { background: var(--primary); color: #fff; border-bottom-right-radius: 0.25rem; }
.assistant .bubble { background: var(--bg); border: 1px solid var(--border); border-bottom-left-radius: 0.25rem; }
.citations { display: flex; flex-wrap: wrap; align-items: center; gap: 0.35rem; }
.label { font-size: 0.7rem; color: var(--muted); }
.cite {
  font-family: ui-monospace, SFMono-Regular, Menlo, monospace; font-size: 0.7rem;
  padding: 0.15rem 0.5rem; border-radius: 999px; border: 1px solid var(--border);
  background: var(--surface); color: var(--ink); cursor: pointer;
}
.cite:hover, .cite.active { background: var(--primary); border-color: var(--primary); color: #fff; }
.cite:focus-visible { outline: 2px solid var(--primary); outline-offset: 2px; }
.commands {
  display: flex; gap: 0.4rem; align-items: center;
  margin-top: 0.4rem; padding-top: 0.4rem; border-top: 1px solid var(--border);
}
.cmd-edit, .cmd-again {
  display: inline-flex; align-items: center; justify-content: center;
  width: 1.75rem; height: 1.75rem; border-radius: 999px;
  border: 1px solid var(--border); background: var(--surface); color: var(--ink);
  cursor: pointer; flex-shrink: 0;
}
.cmd-edit:hover, .cmd-again:hover { background: var(--primary); border-color: var(--primary); color: #fff; }
.cmd-edit:focus-visible, .cmd-again:focus-visible { outline: 2px solid var(--primary); outline-offset: 2px; }
.edit-bar {
  display: flex; gap: 0.4rem; align-items: flex-end; margin-top: 0.4rem;
  padding: 0.4rem; border: 1px solid var(--border); border-radius: 0.6rem;
  background: var(--bg); flex-wrap: wrap;
}
.edit-bar textarea {
  flex: 1; min-width: 0; max-width: 42rem; max-height: 120px;
  padding: 0.45rem 0.5rem; border: 1px solid var(--primary); border-radius: 0.4rem;
  outline: 0; resize: none; font: inherit; font-size: 0.9rem; line-height: 1.45; color: var(--ink);
}
.edit-bar textarea:focus { border-color: var(--primary); box-shadow: 0 0 0 2px rgb(37 99 235 / 0.15); }
.edit-send, .edit-cancel {
  padding: 0.25rem 0.6rem; border-radius: 0.35rem; font: inherit; font-size: 0.78rem;
  cursor: pointer;
}
.edit-send { background: var(--primary); color: #fff; border: 1px solid var(--primary); }
.edit-send:hover { background: #2563eb; }
.edit-cancel { background: var(--surface); border: 1px solid var(--border); color: var(--ink); }
.edit-cancel:hover { background: var(--border); }

</style>