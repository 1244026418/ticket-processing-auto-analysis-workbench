const API_BASE = import.meta.env.VITE_API_BASE_URL || '/api'

async function request(path, options = {}) {
  const { headers = {}, ...requestOptions } = options
  const response = await fetch(`${API_BASE}${path}`, {
    ...requestOptions,
    headers: {
      'Content-Type': 'application/json',
      ...headers,
    },
  })

  if (!response.ok) {
    let message = `请求失败 (${response.status})`
    try {
      const payload = await response.json()
      if (typeof payload.detail === 'string') {
        message = payload.detail
      } else if (Array.isArray(payload.detail)) {
        message = payload.detail.map((item) => item.msg).join('；')
      }
    } catch {
      // Keep the HTTP fallback message when the response has no JSON body.
    }
    throw new Error(message)
  }

  return response.json()
}

export const api = {
  aiConfig: () => request('/ai/config'),
  verifyDeepSeek: (apiKey) =>
    request('/ai/verify', {
      method: 'POST',
      headers: { 'X-DeepSeek-API-Key': apiKey },
    }),
  listTickets: () => request('/tickets?page_size=100'),
  stats: () => request('/stats'),
  ticket: (id) => request(`/tickets/${id}`),
  createTicket: (payload) =>
    request('/tickets', { method: 'POST', body: JSON.stringify(payload) }),
  analyze: (id, { mode, apiKey = '' }) =>
    request(`/tickets/${id}/analyze`, {
      method: 'POST',
      headers: apiKey ? { 'X-DeepSeek-API-Key': apiKey } : {},
      body: JSON.stringify({ mode }),
    }),
  editAnalysis: (id, payload) =>
    request(`/tickets/${id}/analysis`, { method: 'PATCH', body: JSON.stringify(payload) }),
  confirmAnalysis: (id, payload) =>
    request(`/tickets/${id}/analysis/confirm`, {
      method: 'POST',
      body: JSON.stringify(payload),
    }),
  updateStatus: (id, payload) =>
    request(`/tickets/${id}/status`, { method: 'PATCH', body: JSON.stringify(payload) }),
}
