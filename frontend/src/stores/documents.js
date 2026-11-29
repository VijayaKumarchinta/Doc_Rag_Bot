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
      const bad = files.some((f) => {
        const ext = '.' + f.name.split('.').pop().toLowerCase()
        return ![ '.pdf', '.xlsx', '.xls', '.csv' ].includes(ext)
      })
      if (bad) {
        error.value = 'Only .pdf, .xlsx, .xls, and .csv files can be uploaded.'
      } else {
        for (const file of files) {
          await uploadDocument(file)
        }
      }
    } finally {
      await refresh()
    }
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
    refresh,
    upload,
    remove,
    highlight,
  }
})
