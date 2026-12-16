async function req(path, opts = {}) {
  const res = await fetch(path, opts)
  if (!res.ok) {
    let msg = res.statusText
    try { msg = (await res.json()).detail || msg } catch { /* not json */ }
    throw new Error(typeof msg === 'string' ? msg : JSON.stringify(msg))
  }
  return res.json()
}

const json = (method, body) => ({
  method,
  headers: { 'Content-Type': 'application/json' },
  body: JSON.stringify(body),
})

export const api = {
  health: () => req('/api/health'),
  members: () => req('/api/members'),
  addMember: (m) => req('/api/members', json('POST', m)),
  updateMember: (id, m) => req(`/api/members/${id}`, json('PUT', m)),
  deleteMember: (id) => req(`/api/members/${id}`, { method: 'DELETE' }),
  uploadReport: (id, file) => {
    const fd = new FormData()
    fd.append('file', file)
    return req(`/api/members/${id}/reports`, { method: 'POST', body: fd })
  },
  reports: (id) => req(`/api/members/${id}/reports`),
  diet: (id, language) => req(`/api/members/${id}/diet?language=${language}`),
  reminders: (memberId) => req(`/api/reminders?member_id=${memberId}`),
  addReminder: (r) => req('/api/reminders', json('POST', r)),
  toggleReminder: (id, done) => req(`/api/reminders/${id}?done=${done}`, { method: 'PATCH' }),
  deleteReminder: (id) => req(`/api/reminders/${id}`, { method: 'DELETE' }),
  hospitals: (lat, lon, radius, specialty) =>
    req(`/api/hospitals?lat=${lat}&lon=${lon}&radius_km=${radius}&specialty=${encodeURIComponent(specialty)}`),
}

export const TAGS = {
  heart: 'Heart',
  high_bp: 'High BP',
  low_bp: 'Low BP',
  diabetes: 'Sugar (diabetes)',
  bone_recovery: 'Fracture recovery',
  infection_recovery: 'Infection recovery',
  head_injury: 'Head injury',
  kidney: 'Kidney',
}
