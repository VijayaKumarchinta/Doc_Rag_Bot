import { defineStore } from 'pinia'
import { computed, ref } from 'vue'
import {
  listDocuments,
  uploadDocument,
  deleteDocument,
  errorMessage,
} from '../api/client'

const POLL_INTERVAL_MS = 1500
const MAX_POLLS = 240
const MAX_REFRESH_FAILURES = 5

const isIndexing = (doc) => doc.status === 'pending' || doc.status === 'processing'

export const useDocumentsStore = defineStore('documents', () => {
  const documents = ref([])
  const uploading = ref(false)
  const polling = ref(false)
  const error = ref('')
  const readyDocIds = ref([])

  const indexing = computed(() => documents.value.some(isIndexing))
  const readyCount = computed(() => readyDocIds.value.length)

  let pollToken = 0
  const delay = (ms) => new Promise((resolve) => setTimeout(resolve, ms))

  function _syncReadyDocIds() {
    readyDocIds.value = documents.value
      .filter((d) => d.status === 'embedded')
      .map((d) => d.id)
  }

  async function refresh({ keepError = false } = {}) {
    try {
      documents.value = await listDocuments()
      _syncReadyDocIds()
      if (!keepError) error.value = ''
      if (documents.value.some(isIndexing)) pollUntilSettled()
      return true
    } catch (e) {
      if (documents.value.length === 0) {
        error.value = errorMessage(e)
      }
      return false
    }
  }

  async function pollUntilSettled() {
    if (polling.value) return
    const token = ++pollToken
    polling.value = true
    let failures = 0
    try {
      for (let attempt = 0; attempt < MAX_POLLS; attempt += 1) {
        await delay(POLL_INTERVAL_MS)
        if (token !== pollToken) return
        failures = (await refresh({ keepError: true })) ? 0 : failures + 1
        if (failures >= MAX_REFRESH_FAILURES) {
          error.value =
            'Lost contact with the server while indexing. Check that the backend is running, then reopen the documents panel.'
          return
        }
        if (!documents.value.some(isIndexing)) return
      }
    } finally {
      if (token === pollToken) polling.value = false
    }
  }

  async function upload(files) {
    if (!files.length) return
    uploading.value = true
    error.value = ''
    const failures = []

    try {
      for (const file of files) {
        try {
          await uploadDocument(file)
        } catch (e) {
          failures.push(`${file.name}: ${errorMessage(e)}`)
        }
      }
    } finally {
      uploading.value = false
    }

    await refresh()
    if (failures.length) error.value = failures.join(' ')
    if (documents.value.some(isIndexing)) pollUntilSettled()
  }

  async function remove(id) {
    error.value = ''
    try {
      await deleteDocument(id)
    } catch (e) {
      error.value = errorMessage(e)
      return
    }
    await refresh()
  }

  return {
    documents,
    uploading,
    indexing,
    error,
    readyDocIds,
    readyCount,
    refresh,
    upload,
    remove,
  }
})