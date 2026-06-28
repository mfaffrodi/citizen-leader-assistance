const UUID_RE = /^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$/i

export function isUuid(value) {
  return typeof value === 'string' && UUID_RE.test(value)
}

/** Ambil UUID dari string atau objek { id }, abaikan nomor RW/RT mentah. */
export function extractUuid(value) {
  if (value == null || value === '') return null
  if (typeof value === 'string') return isUuid(value) ? value : null
  if (typeof value === 'object' && value.id != null) {
    const id = String(value.id)
    if (id.startsWith('new-rt-') || id.startsWith('new-rw-')) return null
    return isUuid(id) ? id : null
  }
  return null
}

export function parseRwRtNumber(value) {
  if (value == null || value === '') return null
  if (typeof value === 'object') return value.number ?? null
  const n = parseInt(String(value).replace(/\D/g, ''), 10)
  return Number.isFinite(n) && n > 0 ? n : null
}
