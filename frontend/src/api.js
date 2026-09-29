// Single API layer. Contracts follow the backend spec exactly.
export const BASE = import.meta.env.VITE_API_BASE_URL || 'http://127.0.0.1:8000'

async function request(path, options) {
  let res
  try {
    res = await fetch(BASE + path, { headers: { 'Content-Type': 'application/json' }, ...options })
  } catch {
    throw new Error(`Backend unreachable at ${BASE}. Start the FastAPI server and retry.`)
  }
  if (!res.ok) {
    let body = null
    try { body = await res.json() } catch { /* non-JSON error body */ }
    const d = body?.detail ?? body
    const msg = typeof d === 'string' ? d : d ? JSON.stringify(d) : res.statusText
    if (res.status === 404) throw new Error(`Not found: ${msg}`)
    if (res.status === 400 || res.status === 422) throw new Error(`Invalid input: ${msg}`)
    throw new Error(`Model/server error (${res.status}): ${msg}`)
  }
  return res.json()
}

const post = (path, body) => request(path, { method: 'POST', body: JSON.stringify(body) })

export const getHealth = () => request('/health')
export const getWells = () => request('/wells')
export const getWell = (id) => request(`/well/${encodeURIComponent(id)}`)
export const simulate = (well_id, operation_type, parameters) =>
  post('/simulate', { well_id, operation_type, parameters })
export const optimize = (well_id, operation_type, objective = 'net_value') =>
  post('/optimize', { well_id, operation_type, objective })
