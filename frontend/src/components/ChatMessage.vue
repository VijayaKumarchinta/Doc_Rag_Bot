<template>
  <div class="message" :class="message.actorClass">
    <p class="bubble">{{ message.displayText }}</p>

    <div v-if="message.citations && message.citations.length" class="citations" role="group" aria-label="Answer sources">
      <span class="muted small">Sources:</span>
      <button
        v-for="(citation, i) in message.citations"
        :key="i"
        type="button"
        class="chip"
        :class="{ active: citation === message.openCitation }"
        :aria-pressed="citation === message.openCitation"
        @click="chat.toggleCitation(message, citation)"
      >
        {{ citation.label || 'Source ' + (i + 1) }}
      </button>
    </div>

    <p v-if="message.openCitation" class="snippet" role="region" aria-live="polite">
      {{ message.openCitation.snippet }}
    </p>
  </div>
</template>

<script setup>
import { computed } from 'vue'
import { useChatStore } from '../stores/chat'

const props = defineProps({
  // The chat store emits a normalised shape. Session history (replayed from the
  // backend) may still carry the raw backend shape `{ role, content }`, so read
  // the display fields from whichever key the store actually set.
  message: { type: Object, required: true }
})

const chat = useChatStore()

const actorClass = computed(() => {
  if (props.message.role === 'user') return 'user'
  if (props.message.role === 'assistant') return 'assistant'
  return 'assistant'
})

const displayText = computed(() => {
  if (props.message.text !== undefined && props.message.text !== null) {
    return props.message.text
  }
  return props.message.content
})

const openCitation = computed(() => props.message.openCitation)
</script>

<style scoped>
.message {
  display: flex;
  flex-direction: column;
  gap: 0.35rem;
  max-width: 46rem;
}
.message.user {
  align-self: flex-end;
  align-items: flex-end;
}
.bubble {
  margin: 0;
  padding: 0.6rem 0.85rem;
  border-radius: 0.5rem;
  font-size: 0.875rem;
  line-height: 1.55;
  white-space: pre-wrap;
}
.user .bubble {
  background: #2563eb;
  color: #fff;
}
.assistant .bubble {
  background: #f9fafb;
  border: 1px solid #e5e7eb;
}
.citations {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 0.35rem;
}
.chip {
  font-family: ui-monospace, SFMono-Regular, Menlo, monospace;
  font-size: 0.7rem;
  padding: 0.15rem 0.45rem;
  border-radius: 0.35rem;
  border: 1px solid #bfdbfe;
  background: #eff6ff;
  color: #1d4ed8;
  cursor: pointer;
}
.chip.active,
.chip:hover {
  background: #1d4ed8;
  color: #fff;
}
.snippet {
  margin: 0;
  font-family: ui-monospace, SFMono-Regular, Menlo, monospace;
  font-size: 0.72rem;
  background: #fff;
  border-left: 2px solid #93c5fd;
  padding: 0.4rem 0.6rem;
  color: #374151;
  white-space: pre-wrap;
}
.muted {
  color: #6b7280;
  font-size: 0.8rem;
}
.small {
  font-size: 0.7rem;
}
</style>
