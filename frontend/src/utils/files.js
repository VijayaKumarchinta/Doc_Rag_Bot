// Shared file rules for the composer and the documents panel.
export const ACCEPT = '.pdf,.xlsx,.xls,.csv'
export const MAX_BYTES = 25 * 1024 * 1024
const EXTENSIONS = ['.pdf', '.xlsx', '.xls', '.csv']

export function formatSize(bytes) {
  if (bytes < 1024 * 1024) return Math.max(1, Math.round(bytes / 1024)) + ' KB'
  return (bytes / (1024 * 1024)).toFixed(1) + ' MB'
}

// Splits a list of files into accepted files and human-readable errors.
export function validateFiles(files) {
  const valid = []
  const errors = []
  for (const file of files) {
    const dot = file.name.lastIndexOf('.')
    const ext = dot >= 0 ? file.name.slice(dot).toLowerCase() : ''
    if (!EXTENSIONS.includes(ext)) {
      errors.push(`${file.name} is not supported. Use .pdf, .xlsx, .xls or .csv.`)
    } else if (file.size > MAX_BYTES) {
      errors.push(`${file.name} is over the 25 MB limit.`)
    } else if (file.size === 0) {
      errors.push(`${file.name} is empty.`)
    } else {
      valid.push(file)
    }
  }
  return { valid, errors }
}