import { defineStore } from 'pinia'
import { ref } from 'vue'
import {
  listDocuments,
  uploadDocument,
  deleteDocument,
  errorMessage,
} from '../api/client'

export const useDocumentsStore = defineStore('documents', () => {
  const documents = ref([])
  const uploading = ref(false)
  const error = ref('')
  const highlightedId = ref(null)
  const confirmingId = ref(null)
  const polling = ref(false)

  async function refresh() {
    let ok = false
    try {
      documents.value = await listDocuments()
      ok = true
      error.value = ''
    } catch (e) {
      // Keep the last-known-good list if the backend is down; only surface a
      // new message when we come back online with nothing to show.
      if (!ok && documents.value.length === 0) {
        error.value = errorMessage(e)
      }
    } finally {
      uploading.value = false
    }
  }

  async function upload(files) {
    if (!files.length) return
    uploading.value = true
    error.value = ''
    try {
      for (const file of files) {
        await uploadDocument(file)
      }
      // Refresh immediately after upload completes (backend processed synchronously).
      await refresh()
      // Poll for status changes until all docs reach a terminal state.
      polling.value = true
      await pollUntilReady()
      polling.value = false
    } catch (e) {
      error.value = errorMessage(e)
    } finally {
      uploading.value = false
    }
  }

  // Poll the document list until every document is in a terminal state
  // (embedded or failed). This keeps the UI in sync when ingestion takes
  // longer than a single round-trip.
  async function pollUntilReady(opts = {}) {
    if (opts.pollCount === undefined) opts.pollCount = 0
    if (opts.pollCount > 40) return // ~2 minutes at 3s intervals
    const ready = documents.value.every(
      (d) => d.status === 'embedded' || d.status === 'failed',
    )
    if (ready) return
    await new Promise((r) => setTimeout(r, 3000))
    await refresh()
    return pollUntilReady({ pollCount: opts.pollCount + 1 })
  }

  function setUploadError(message) {
    error.value = message
  }

  async function remove(id, opts = {}) {
    if (opts.confirm === false) return
    if (confirmingId.value) return
    confirmingId.value = id
    if (!confirm(opts.message || 'Remove this document?')) {
      confirmingId.value = null
      return
    }
    error.value = ''
    try {
      await deleteDocument(id)
    } catch (e) {
      error.value = errorMessage(e)
    } finally {
      await refresh()
      confirmingId.value = null
    }
  }

  function highlight(docId) {
    highlightedId.value = highlightedId.value === docId ? null : docId
  }

  return {
    documents,
    uploading,
    error,
    highlightedId,
    confirmingId,
    polling,
    refresh,
    upload,
    remove,
    highlight,
  }
})
