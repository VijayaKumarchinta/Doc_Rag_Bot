<template>
  <article class="message" :class="message.role">
    <div class="avatar" :class="message.role" aria-hidden="true">
      <svg v-if="message.role === 'assistant'" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2">
        <path d="M12 2L2 7l10 5 10-5-10-5z"/>
        <path d="M2 12l10 5 10-5"/>
        <path d="M2 17l10 5 10-5"/>
      </svg>
      <svg v-else viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2">
        <path d="M20 21v-2a4 4 0 0 0-4-4H8a4 4 0 0 0-4 4v2"/>
        <circle cx="12" cy="7" r="4"/>
      </svg>
    </div>

    <div class="bubble-wrap">
      <div class="bubble">
        <!-- Message meta (role label + timestamp placeholder) -->
        <div v-if="showMeta" class="meta-row" aria-hidden="true">
          <span class="meta-label">{{ metaLabel }}</span>
        </div>

        <div class="content">{{ message.text }}</div>

        <!-- Citations -->
        <div v-if="message.citations?.length" class="citations">
          <span class="citations-label">Sources</span>
          <div class="citation-chips">
            <button
              v-for="(cite, idx) in message.citations"
              :key="idx"
              class="chip"
              @click="toggleCitation(idx)"
              :class="{ active: activeCitation === idx }"
            >
              {{ idx + 1 }}. {{ cite.label || 'Source' }}
            </button>
          </div>

          <!-- Expanded Citation Detail -->
          <Transition name="expand">
            <div v-if="activeCitation !== null" class="citation-detail">
              <p class="snippet">{{ message.citations[activeCitation].snippet }}</p>
            </div>
          </Transition>
        </div>
      </div>

      <!-- Action buttons -->
      <div class="actions">
        <!-- Copy -->
        <button type="button" class="action-btn" title="Copy message" aria-label="Copy message to clipboard" @click="copyMessage">
          <svg viewBox="0 0 24 24" width="14" height="14" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">
            <rect x="9" y="9" width="13" height="13" rx="2" ry="2"/>
            <path d="M5 15H4a2 2 0 0 1-2-2V4a2 2 0 0 1 2-2h9a2 2 0 0 1 2 2v1"/>
          </svg>
        </button>

        <!-- Edit (user messages only) -->
        <button
          v-if="message.role === 'user'"
          type="button"
          class="action-btn"
          title="Edit question"
          aria-label="Edit this question"
          @click="startEdit"
        >
          <svg viewBox="0 0 24 24" width="14" height="14" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">
            <path d="M11 4H4a2 2 0 0 0-2 2v14a2 2 0 0 0 2 2h14a2 2 0 0 0 2-2v-7"/>
            <path d="M18.5 2.5a2.121 2.121 0 0 1 3 3L12 15l-4 1 1-4 9.5-9.5z"/>
          </svg>
        </button>

        <!-- Resume / Follow-up (assistant messages only) -->
        <button
          v-if="message.role === 'assistant'"
          type="button"
          class="action-btn"
          title="Continue this thread"
          aria-label="Ask a follow-up to this answer"
          @click="resume"
        >
          <svg viewBox="0 0 24 24" width="14" height="14" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">
            <path d="M12 2v4M12 18v4M4.93 4.93l2.83 2.83M16.24 16.24l2.83 2.83M2 12h4M18 12h4M4.93 19.07l2.83-2.83M16.24 7.76l2.83-2.83"/>
          </svg>
        </button>
      </div>
    </div>

    <!-- Inline edit mode (user messages only) -->
    <Transition name="edit">
      <div v-if="editing" class="edit-panel">
        <label for="edit-input" class="sr-only">Edit your question</label>
        <textarea
          id="edit-input"
          ref="editField"
          v-model="editText"
          rows="2"
          placeholder="Edit your question…"
          class="edit-textarea"
          :disabled="chat.asking"
        ></textarea>
        <div class="edit-actions">
          <button type="button" class="edit-save" @click="saveEdit" :disabled="!canSaveEdit || chat.asking">
            Save
          </button>
          <button type="button" class="edit-cancel" @click="cancelEdit">
            Cancel
          </button>
        </div>
      </div>
    </Transition>
  </article>
</template>

<script setup>
import { ref, computed, nextTick } from 'vue'
import { useChatStore } from '../stores/chat'

const props = defineProps({
  message: Object,
})

const chat = useChatStore()
const activeCitation = ref(null)
const editing = ref(false)
const editText = ref('')
const editField = ref(null)

const showMeta = computed(() => props.message.role === 'assistant' && props.message.followUp)

const metaLabel = computed(() => {
  if (props.message.role === 'user') return 'You'
  return 'Document RAG assistant'
})

function toggleCitation(idx) {
  activeCitation.value = activeCitation.value === idx ? null : idx
}

async function copyMessage() {
  const text = props.message.text
  try {
    await navigator.clipboard.writeText(text)
  } catch {
    // Fallback: select the text node (no-op if clipboard unavailable)
    const range = document.createRange()
    const sel = window.getSelection()
    range.selectNodeContents(document.querySelector('.content') || document.createDocumentFragment())
    sel.removeAllRanges()
  }
}

function startEdit() {
  editText.value = props.message.text
  editing.value = true
  nextTick(() => {
    editField.value?.focus()
    editField.value?.select()
  })
}

function cancelEdit() {
  editing.value = false
  editText.value = ''
}

const canSaveEdit = computed(() => {
  const trimmed = editText.value.trim()
  return trimmed.length > 0 && trimmed !== props.message.text
})

async function saveEdit() {
  const newText = editText.value.trim()
  if (!canSaveEdit.value) return
  editing.value = false
  editText.value = ''
  const historyIndex = chat.questionHistory.findIndex((q) => q.text === props.message.text)
  await chat.editQuestion(
    historyIndex,
    newText,
    historyIndex < 0 ? props.message.text : null,
  )
}

function resume() {
  // Re-send the last user question so the user can steer the conversation.
  chat.resendLastUserQuestion()
}
</script>

<style scoped>
.message {
  display: flex;
  gap: var(--sp-3);
  max-width: 780px;
  margin: 0 auto var(--sp-5);
  padding: 0 var(--sp-4);
  animation: message-in 300ms cubic-bezier(0.22, 1, 0.36, 1) both;
}

.message.user {
  flex-direction: row-reverse;
}

@keyframes message-in {
  from { opacity: 0; transform: translateY(8px); }
  to { opacity: 1; transform: translateY(0); }
}

.avatar {
  width: 34px;
  height: 34px;
  border-radius: 50%;
  display: flex;
  align-items: center;
  justify-content: center;
  flex-shrink: 0;
  transition: background var(--transition-fast);
}

.avatar svg {
  width: 18px;
  height: 18px;
  stroke-width: 1.8;
}

.avatar.assistant {
  background: var(--primary);
  color: white;
}

.avatar.user {
  background: var(--surface);
  color: var(--ink);
  border: 1px solid var(--border);
}

/* ---- Bubble wrap (bubble + actions) ---- */
.bubble-wrap {
  display: flex;
  flex-direction: column;
  gap: var(--sp-2);
  flex: 1;
  min-width: 0;
}

.bubble {
  background: var(--surface);
  padding: var(--sp-4) var(--sp-4);
  border-radius: var(--radius-lg);
  box-shadow: var(--shadow-sm);
  max-width: 100%;
  position: relative;
  border: 1px solid var(--border);
}

.user .bubble {
  background: var(--primary);
  color: white;
  border-color: var(--primary);
  border-bottom-left-radius: 4px;
  box-shadow: 0 2px 8px -2px rgb(79 70 229 / 0.25);
}

.user .content {
  text-align: left;
}

.assistant .bubble {
  background: var(--surface);
  color: var(--ink);
  border-bottom-right-radius: 4px;
}

/* ---- Meta row (role label) ---- */
.meta-row {
  display: flex;
  align-items: center;
  gap: var(--sp-2);
  margin-bottom: var(--sp-2);
  padding-bottom: var(--sp-2);
  border-bottom: 1px solid var(--border);
}

.meta-label {
  font-size: var(--text-xs);
  color: var(--muted);
  font-weight: 600;
  text-transform: uppercase;
  letter-spacing: 0.05em;
}

.user .meta-row {
  border-bottom-color: rgba(255, 255, 255, 0.25);
}

.user .meta-label {
  color: rgba(255, 255, 255, 0.7);
}

/* ---- Content ---- */
.content {
  font-size: var(--text-md);
  line-height: 1.65;
  white-space: pre-wrap;
  word-break: break-word;
}

.user .content {
  font-size: var(--text-md);
}

/* ---- Actions row ---- */
.actions {
  display: flex;
  gap: var(--sp-1);
  opacity: 0;
  transition: opacity var(--transition-fast);
}

.message:hover .actions,
.message:focus-within .actions {
  opacity: 1;
}

.action-btn {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  width: 1.75rem;
  height: 1.75rem;
  padding: 0;
  border: 0;
  border-radius: var(--radius-sm);
  background: transparent;
  color: var(--muted);
  cursor: pointer;
  transition: color var(--transition-fast), background var(--transition-fast);
  flex-shrink: 0;
}

.action-btn:hover {
  background: var(--surface-2);
  color: var(--ink);
}

.user .action-btn:hover {
  background: rgba(255, 255, 255, 0.15);
  color: white;
}

.action-btn:focus-visible {
  outline: 2px solid var(--primary);
  outline-offset: 2px;
}

/* ---- Citations ---- */
.citations {
  margin-top: var(--sp-3);
  padding-top: var(--sp-3);
  border-top: 1px solid var(--border);
}

.citations-label {
  font-size: var(--text-xs);
  text-transform: uppercase;
  letter-spacing: 0.06em;
  color: var(--muted);
  font-weight: 600;
  display: block;
  margin-bottom: var(--sp-2);
}

.citation-chips {
  display: flex;
  flex-wrap: wrap;
  gap: var(--sp-2);
}

.chip {
  background: var(--bg);
  border: 1px solid var(--border);
  padding: 5px 11px;
  border-radius: var(--radius-full);
  font-size: var(--text-xs);
  color: var(--ink-secondary);
  cursor: pointer;
  transition: border-color var(--transition-fast), color var(--transition-fast), background var(--transition-fast);
  font-family: inherit;
  font-weight: 500;
}

.chip:hover {
  border-color: var(--primary);
  color: var(--primary);
  background: var(--primary-light);
}

.chip.active {
  background: var(--primary-light);
  border-color: var(--primary-200);
  color: var(--primary-dark);
  font-weight: 600;
}

.citation-detail {
  margin-top: var(--sp-3);
  background: var(--surface-2);
  padding: var(--sp-3) var(--sp-3);
  border-radius: var(--radius-sm);
  font-size: 0.85rem;
  color: var(--ink-secondary);
  border-left: 3px solid var(--primary);
}

.snippet {
  margin: 0;
  font-style: italic;
  line-height: 1.5;
}

.expand-enter-active,
.expand-leave-active {
  transition: opacity 0.2s ease, transform 0.2s ease;
}

.expand-enter-from,
.expand-leave-to {
  opacity: 0;
  transform: translateY(-4px);
}

/* ---- Inline edit panel ---- */
.edit-panel {
  margin-top: var(--sp-2);
  background: var(--surface);
  border: 1px solid var(--primary);
  border-radius: var(--radius);
  padding: var(--sp-3);
  box-shadow: var(--shadow-md);
}

.edit-textarea {
  width: 100%;
  padding: var(--sp-2) var(--sp-3);
  border: 1px solid var(--border);
  border-radius: var(--radius-sm);
  font: inherit;
  font-size: var(--text-md);
  color: var(--ink);
  background: var(--surface);
  resize: vertical;
  min-height: 3.5rem;
  max-height: 8rem;
  outline: none;
}

.edit-textarea:focus {
  border-color: var(--primary);
  box-shadow: var(--shadow-focus);
}

.edit-textarea:disabled {
  opacity: 0.6;
  cursor: not-allowed;
}

.edit-actions {
  display: flex;
  gap: var(--sp-2);
  margin-top: var(--sp-2);
  justify-content: flex-end;
}

.edit-save, .edit-cancel {
  padding: 4px 12px;
  border-radius: var(--radius-sm);
  font: inherit;
  font-size: var(--text-sm);
  font-weight: 500;
  cursor: pointer;
  border: 0;
  transition: background var(--transition-fast), opacity var(--transition-fast);
}

.edit-save {
  background: var(--primary);
  color: white;
}

.edit-save:hover:not(:disabled) {
  background: var(--primary-dark);
}

.edit-save:disabled {
  opacity: 0.45;
  cursor: not-allowed;
}

.edit-save:focus-visible {
  outline: 2px solid var(--primary);
  outline-offset: 2px;
}

.edit-cancel {
  background: var(--surface-2);
  color: var(--ink-secondary);
  border: 1px solid var(--border);
}

.edit-cancel:hover {
  background: var(--surface-hover);
  color: var(--ink);
}

.edit-cancel:focus-visible {
  outline: 2px solid var(--primary);
  outline-offset: 2px;
}

.edit-enter-active,
.edit-leave-active {
  transition: opacity 0.2s ease, transform 0.2s var(--ease-spring);
}

.edit-enter-from,
.edit-leave-to {
  opacity: 0;
  transform: translateY(-4px);
}

.sr-only {
  position: absolute;
  width: 1px;
  height: 1px;
  padding: 0;
  margin: -1px;
  overflow: hidden;
  clip: rect(0, 0, 0, 0);
  white-space: nowrap;
  border: 0;
}
</style>
