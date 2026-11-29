<template>
  <div class="composer">
    <select v-model="scope" class="scope">
      <option value="">All files</option>
      <option v-for="doc in docs.documents" :key="doc.id" :value="doc.id">
        {{ doc.filename }}
      </option>
    </select>

    <form class="ask" @submit.prevent="submit" novalidate>
      <input
        v-model="question"
        type="text"
        inputmode="text"
        autocomplete="off"
        placeholder="Ask a question about your files…"
        :disabled="chat.asking"
        @keydown.enter="submit"
      />
      <button type="submit" :disabled="chat.asking || !question.trim()">
        Ask
      </button>
    </form>
  </div>
</template>

<script setup>
import { ref, watch } from 'vue'
import { useChatStore } from '../stores/chat'
import { useDocumentsStore } from '../stores/documents'

const chat = useChatStore()
const docs = useDocumentsStore()
const question = ref('')
const scope = ref('')

// Removing the selected file resets the scope back to all files.
watch(
  () => docs.documents.map((doc) => doc.id),
  (ids) => {
    if (scope.value && !ids.includes(scope.value)) scope.value = ''
  },
)

async function submit() {
  const text = question.value.trim()
  if (!text) return
  question.value = ''
  await chat.ask(text, scope.value ? [scope.value] : null)
}
</script>

<style scoped>
.composer {
  border-top: 1px solid #e5e7eb;
  padding: 0.85rem 1.5rem;
  display: flex;
  gap: 0.5rem;
  align-items: center;
}
.scope {
  font-size: 0.78rem;
  max-width: 11rem;
  padding: 0.5rem;
  border: 1px solid #e5e7eb;
  border-radius: 0.4rem;
  background: #fff;
}
.ask {
  flex: 1;
  display: flex;
  gap: 0.5rem;
}
.ask input {
  flex: 1;
  padding: 0.55rem 0.7rem;
  font-size: 0.875rem;
  border: 1px solid #e5e7eb;
  border-radius: 0.4rem;
}
.ask input:focus {
  outline: none;
  border-color: #2563eb;
  box-shadow: 0 0 0 2px rgb(37 99 235 / 0.15);
}
.ask button {
  padding: 0.55rem 1rem;
  font-size: 0.85rem;
  font-weight: 500;
  color: #fff;
  background: #2563eb;
  border: none;
  border-radius: 0.4rem;
  cursor: pointer;
}
.ask button:disabled {
  opacity: 0.55;
  cursor: not-allowed;
}
</style>
