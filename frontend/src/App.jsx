import React, { useCallback, useEffect, useRef, useState } from 'react'
import { api, getStoredToken, setStoredToken } from './api/client'
import Layout from './components/Layout'
import LoginModal from './components/LoginModal'
import AIInsights from './pages/AIInsights'
import CleaningManagement from './pages/CleaningManagement'
import DeviceManagement from './pages/DeviceManagement'
import LiveMonitoring from './pages/LiveMonitoring'
import MaintenanceAlerts from './pages/MaintenanceAlerts'
import OverviewDashboard from './pages/OverviewDashboard'
import UsageAnalytics from './pages/UsageAnalytics'

export default function App() {
  const [activeTab, setActiveTab] = useState('overview')
  const [snapshot, setSnapshot] = useState(null)
  const [wsConnected, setWsConnected] = useState(false)
  const [user, setUser] = useState(null)
  const [loginOpen, setLoginOpen] = useState(false)
  const [actionMessage, setActionMessage] = useState(null)
  const wsRef = useRef(null)

  const showNotice = (text, type = 'success') => {
    setActionMessage({ text, type })
    setTimeout(() => setActionMessage(null), 5000)
  }

  useEffect(() => {
    if (getStoredToken()) {
      api
        .getMe()
        .then(setUser)
        .catch(() => setStoredToken(''))
    }
    api.getOverview('esp32-unit-01').then(setSnapshot).catch(() => {})
  }, [])

  // Real-time WebSocket stream with automatic reconnect
  useEffect(() => {
    let cancelled = false
    let timer = null

    const connect = () => {
      const proto = window.location.protocol === 'https:' ? 'wss:' : 'ws:'
      const wsUrl = `${proto}//${window.location.host}/ws/live`
      const ws = new WebSocket(wsUrl)
      wsRef.current = ws

      ws.onopen = () => {
        if (!cancelled) setWsConnected(true)
      }
      ws.onmessage = (event) => {
        try {
          const msg = JSON.parse(event.data)
          if (msg.type === 'telemetry' && msg.data) {
            setSnapshot(msg.data)
          }
        } catch {
          // ignore
        }
      }
      ws.onclose = () => {
        if (!cancelled) {
          setWsConnected(false)
          timer = setTimeout(connect, 2500)
        }
      }
      ws.onerror = () => ws.close()
    }

    connect()
    return () => {
      cancelled = true
      clearTimeout(timer)
      if (wsRef.current) wsRef.current.close()
    }
  }, [])

  const handleLoginSuccess = (data) => {
    setStoredToken(data.access_token)
    setUser({ username: data.username, full_name: data.full_name, role: data.role })
    showNotice(`Signed in as ${data.username}`)
  }

  const handleLogout = () => {
    setStoredToken('')
    setUser(null)
    showNotice('Signed out of administrator session.')
  }

  const handleToggleMode = useCallback(async () => {
    const current = snapshot?.device?.operation_mode || 'simulation'
    const next = current === 'simulation' ? 'hardware' : 'simulation'
    try {
      await api.switchMode('esp32-unit-01', next)
      showNotice(`Switched operation mode to ${next.toUpperCase()}.`)
    } catch (err) {
      if (err.status === 401) setLoginOpen(true)
      else showNotice(err.message, 'error')
    }
  }, [snapshot])

  const handleToggleEstop = useCallback(async () => {
    const isEstop = snapshot?.device?.emergency_stop
    try {
      if (isEstop) {
        await api.resetEstop('esp32-unit-01')
        showNotice('Emergency Stop reset. Normal automation resumed.')
      } else {
        await api.engageEstop('esp32-unit-01')
        showNotice('EMERGENCY STOP ENGAGED!', 'error')
      }
    } catch (err) {
      if (err.status === 401) setLoginOpen(true)
      else showNotice(err.message, 'error')
    }
  }, [snapshot])

  const handleTriggerClean = async (forceVerifyFail = false) => {
    try {
      const cycle = await api.triggerCleaning('esp32-unit-01', forceVerifyFail)
      showNotice(`Cleaning cycle #${cycle.id} started (${cycle.status}).`)
    } catch (err) {
      if (err.status === 401) setLoginOpen(true)
      else showNotice(err.message, 'error')
    }
  }

  const handleInjectScenario = async (scenario) => {
    try {
      await api.injectScenario('esp32-unit-01', scenario)
      showNotice(`Scenario "${scenario.replace('_', ' ')}" injected.`)
    } catch (err) {
      if (err.status === 401) setLoginOpen(true)
      else showNotice(err.message, 'error')
    }
  }

  return (
    <>
      <Layout
        activeTab={activeTab}
        onTabChange={setActiveTab}
        snapshot={snapshot}
        wsConnected={wsConnected}
        user={user}
        onOpenLogin={() => setLoginOpen(true)}
        onLogout={handleLogout}
        onToggleMode={handleToggleMode}
        onToggleEstop={handleToggleEstop}
      >
        {activeTab === 'overview' && (
          <OverviewDashboard
            snapshot={snapshot}
            onTriggerClean={handleTriggerClean}
            onInjectScenario={handleInjectScenario}
            onNavigate={setActiveTab}
            actionMessage={actionMessage}
          />
        )}
        {activeTab === 'live' && <LiveMonitoring snapshot={snapshot} />}
        {activeTab === 'cleaning' && (
          <CleaningManagement
            snapshot={snapshot}
            onTriggerClean={handleTriggerClean}
            actionMessage={actionMessage}
          />
        )}
        {activeTab === 'analytics' && <UsageAnalytics />}
        {activeTab === 'alerts' && (
          <MaintenanceAlerts snapshot={snapshot} onRequireAuth={() => setLoginOpen(true)} />
        )}
        {activeTab === 'devices' && (
          <DeviceManagement
            snapshot={snapshot}
            onToggleMode={handleToggleMode}
            onRequireAuth={() => setLoginOpen(true)}
          />
        )}
        {activeTab === 'ai' && <AIInsights />}
      </Layout>

      <LoginModal
        open={loginOpen}
        onClose={() => setLoginOpen(false)}
        onSuccess={handleLoginSuccess}
      />
    </>
  )
}

