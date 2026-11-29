<template>
  <div class="message" :class="actorClass">
    <p class="bubble">{{ displayText }}</p>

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

    <p v-if="message.openCitation" class="snippet" role="region" aria-live="polite">
      {{ message.openCitation.snippet }}
    </p>
  </div>
</template>

<script setup>
import { computed } from 'vue'
import { useChatStore } from '../stores/chat'

const props = defineProps({
  // The chat store emits a normalised shape. Session history replayed from the
  // backend may carry the raw shape `{ role, content }`, so read either key.
  message: { type: Object, required: true },
})

const chat = useChatStore()

const actorClass = computed(() => (props.message.role === 'user' ? 'user' : 'assistant'))
const displayText = computed(() => props.message.text ?? props.message.content ?? '')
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
.snippet {
  margin: 0; font-family: ui-monospace, SFMono-Regular, Menlo, monospace; font-size: 0.72rem;
  background: var(--bg); border-left: 2px solid var(--primary); padding: 0.4rem 0.6rem;
  color: var(--ink); white-space: pre-wrap; overflow-wrap: anywhere;
}
</style>