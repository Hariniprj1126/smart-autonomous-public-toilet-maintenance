const API_BASE = '/api/v1'

export function getStoredToken() {
  return localStorage.getItem('smart_toilet_token') || ''
}

export function setStoredToken(token) {
  if (token) {
    localStorage.setItem('smart_toilet_token', token)
  } else {
    localStorage.removeItem('smart_toilet_token')
  }
}

export async function apiRequest(path, options = {}) {
  const token = getStoredToken()
  const headers = {
    'Content-Type': 'application/json',
    ...(options.headers || {}),
  }
  if (token) {
    headers.Authorization = `Bearer ${token}`
  }

  const res = await fetch(`${API_BASE}${path}`, {
    ...options,
    headers,
  })

  if (!res.ok) {
    let message = `Request failed (${res.status})`
    try {
      const err = await res.json()
      message = err.detail || err.message || message
    } catch {
      // ignore parse failure
    }
    const error = new Error(message)
    error.status = res.status
    throw error
  }
  return res.json()
}

export const api = {
  login: (username, password) =>
    apiRequest('/auth/login', {
      method: 'POST',
      body: JSON.stringify({ username, password }),
    }),
  getMe: () => apiRequest('/auth/me'),
  getOverview: (deviceId = 'esp32-unit-01') =>
    apiRequest(`/dashboard/overview?device_id=${deviceId}`),
  getSensorHistory: (deviceId = 'esp32-unit-01', limit = 40) =>
    apiRequest(`/sensors/history?device_id=${deviceId}&limit=${limit}`),
  triggerCleaning: (deviceId = 'esp32-unit-01', forceVerifyFail = false) =>
    apiRequest('/cleaning/trigger', {
      method: 'POST',
      body: JSON.stringify({ device_id: deviceId, force_verify_fail: forceVerifyFail }),
    }),
  getCleaningHistory: (deviceId = 'esp32-unit-01') =>
    apiRequest(`/cleaning/history?device_id=${deviceId}`),
  getUsageAnalytics: (deviceId = 'esp32-unit-01', days = 14) =>
    apiRequest(`/analytics/usage?device_id=${deviceId}&days=${days}`),
  getAlerts: (deviceId = 'esp32-unit-01', status = 'all') =>
    apiRequest(`/alerts?device_id=${deviceId}&status=${status}`),
  updateAlert: (alertId, status) =>
    apiRequest(`/alerts/${alertId}`, {
      method: 'PATCH',
      body: JSON.stringify({ status }),
    }),
  getWasteLogs: (deviceId = 'esp32-unit-01') =>
    apiRequest(`/alerts/waste/logs?device_id=${deviceId}`),
  collectWaste: (deviceId = 'esp32-unit-01', notes = '') =>
    apiRequest('/alerts/waste/collect', {
      method: 'POST',
      body: JSON.stringify({ device_id: deviceId, notes }),
    }),
  getDeviceDetail: (deviceId = 'esp32-unit-01') =>
    apiRequest(`/devices/${deviceId}`),
  switchMode: (deviceId, mode) =>
    apiRequest(`/devices/${deviceId}/mode`, {
      method: 'POST',
      body: JSON.stringify({ mode }),
    }),
  controlActuator: (deviceId, actuator, state) =>
    apiRequest(`/devices/${deviceId}/actuator`, {
      method: 'POST',
      body: JSON.stringify({ actuator, state }),
    }),
  engageEstop: (deviceId) =>
    apiRequest(`/devices/${deviceId}/estop`, { method: 'POST' }),
  resetEstop: (deviceId) =>
    apiRequest(`/devices/${deviceId}/estop/reset`, { method: 'POST' }),
  injectScenario: (deviceId, scenario) =>
    apiRequest(`/devices/${deviceId}/simulate`, {
      method: 'POST',
      body: JSON.stringify({ scenario }),
    }),
  updateConfig: (deviceId, payload) =>
    apiRequest(`/devices/${deviceId}/config`, {
      method: 'PATCH',
      body: JSON.stringify(payload),
    }),
  getAiInsights: (deviceId = 'esp32-unit-01') =>
    apiRequest(`/ai/insights?device_id=${deviceId}`),
}

