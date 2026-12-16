import React, { useState } from 'react'
import {
  Activity,
  AlertTriangle,
  BarChart3,
  Brain,
  Cpu,
  LayoutDashboard,
  LogIn,
  LogOut,
  Menu,
  OctagonAlert,
  RotateCcw,
  ShieldCheck,
  Sparkles,
  Wifi,
  WifiOff,
  X,
} from 'lucide-react'

const NAV_ITEMS = [
  { id: 'overview', label: 'Overview Dashboard', icon: LayoutDashboard },
  { id: 'live', label: 'Live Monitoring', icon: Activity },
  { id: 'cleaning', label: 'Cleaning Management', icon: Sparkles },
  { id: 'analytics', label: 'Usage Analytics', icon: BarChart3 },
  { id: 'alerts', label: 'Maintenance Alerts', icon: AlertTriangle },
  { id: 'devices', label: 'Device Management', icon: Cpu },
  { id: 'ai', label: 'AI Insights', icon: Brain },
]

export default function Layout({
  activeTab,
  onTabChange,
  snapshot,
  wsConnected,
  user,
  onOpenLogin,
  onLogout,
  onToggleMode,
  onToggleEstop,
  children,
}) {
  const [mobileOpen, setMobileOpen] = useState(false)
  const device = snapshot?.device
  const alertCount = snapshot?.active_alerts_count || 0
  const isEstop = device?.emergency_stop
  const isSim = device?.operation_mode !== 'hardware'

  const SidebarContent = () => (
    <div className="flex h-full flex-col justify-between">
      <div>
        <div className="flex items-center gap-3 border-b border-slate-800 px-5 py-4">
          <div className="flex h-10 w-10 items-center justify-center rounded-xl bg-cyan-500/15 text-cyan-400 ring-1 ring-cyan-500/30">
            <ShieldCheck className="h-6 w-6" />
          </div>
          <div>
            <h1 className="text-sm font-bold tracking-wide text-white">SanitAI IoT</h1>
            <p className="text-[11px] text-slate-400">Autonomous Toilet System</p>
          </div>
        </div>

        <nav className="mt-4 space-y-1 px-3">
          {NAV_ITEMS.map((item) => {
            const Icon = item.icon
            const active = activeTab === item.id
            return (
              <button
                key={item.id}
                onClick={() => {
                  onTabChange(item.id)
                  setMobileOpen(false)
                }}
                className={`flex w-full items-center justify-between rounded-xl px-3.5 py-2.5 text-sm font-medium transition ${
                  active
                    ? 'bg-cyan-500/15 text-cyan-300 ring-1 ring-cyan-500/30'
                    : 'text-slate-400 hover:bg-slate-800/70 hover:text-slate-200'
                }`}
              >
                <span className="flex items-center gap-3">
                  <Icon className="h-4 w-4" />
                  {item.label}
                </span>
                {item.id === 'alerts' && alertCount > 0 && (
                  <span className="rounded-full bg-rose-500 px-2 py-0.5 text-[10px] font-bold text-white">
                    {alertCount}
                  </span>
                )}
              </button>
            )
          })}
        </nav>
      </div>

      <div className="border-t border-slate-800 p-4">
        <div className="rounded-xl border border-slate-800 bg-slate-950/70 p-3 text-xs">
          <div className="flex items-center justify-between text-slate-400">
            <span>Unit ID</span>
            <span className="font-mono text-slate-200">{device?.id || 'esp32-unit-01'}</span>
          </div>
          <div className="mt-1.5 flex items-center justify-between text-slate-400">
            <span>Status</span>
            <span className={`font-medium ${device?.is_online ? 'text-emerald-400' : 'text-rose-400'}`}>
              {device?.is_online ? 'Online' : 'Offline'}
            </span>
          </div>
        </div>
      </div>
    </div>
  )

  return (
    <div className="flex min-h-screen bg-slate-950 text-slate-100">
      {/* Desktop Sidebar */}
      <aside className="hidden w-64 shrink-0 border-r border-slate-800 bg-slate-900/70 lg:block">
        <SidebarContent />
      </aside>

      {/* Mobile Drawer */}
      {mobileOpen && (
        <div className="fixed inset-0 z-50 flex lg:hidden">
          <div className="w-64 border-r border-slate-800 bg-slate-900">
            <div className="flex justify-end p-2">
              <button onClick={() => setMobileOpen(false)} className="p-2 text-slate-400">
                <X className="h-5 w-5" />
              </button>
            </div>
            <SidebarContent />
          </div>
          <div className="flex-1 bg-black/60" onClick={() => setMobileOpen(false)} />
        </div>
      )}

      {/* Main Content */}
      <div className="flex flex-1 flex-col overflow-x-hidden">
        {/* Top Bar */}
        <header className="sticky top-0 z-30 flex flex-wrap items-center justify-between gap-3 border-b border-slate-800 bg-slate-900/80 px-4 py-3 backdrop-blur-md lg:px-6">
          <div className="flex items-center gap-3">
            <button
              onClick={() => setMobileOpen(true)}
              className="rounded-lg border border-slate-800 p-2 text-slate-300 lg:hidden"
            >
              <Menu className="h-5 w-5" />
            </button>
            <div>
              <h2 className="text-base font-semibold text-white">
                {NAV_ITEMS.find((n) => n.id === activeTab)?.label}
              </h2>
              <p className="text-xs text-slate-400">{device?.location || 'Central Metro Concourse'}</p>
            </div>
          </div>

          <div className="flex flex-wrap items-center gap-2.5">
            {/* WebSocket Status */}
            <div
              className={`flex items-center gap-1.5 rounded-full border px-2.5 py-1 text-xs font-medium ${
                wsConnected
                  ? 'border-emerald-500/30 bg-emerald-500/10 text-emerald-300'
                  : 'border-amber-500/30 bg-amber-500/10 text-amber-300'
              }`}
            >
              {wsConnected ? <Wifi className="h-3.5 w-3.5" /> : <WifiOff className="h-3.5 w-3.5" />}
              <span>{wsConnected ? 'Live Stream' : 'Reconnecting'}</span>
            </div>

            {/* Simulation / Hardware Toggle */}
            <button
              onClick={onToggleMode}
              title="Toggle Simulation Mode / Real Hardware Mode"
              className={`rounded-full border px-3 py-1 text-xs font-semibold transition ${
                isSim
                  ? 'border-violet-500/40 bg-violet-500/15 text-violet-300 hover:bg-violet-500/25'
                  : 'border-cyan-500/40 bg-cyan-500/15 text-cyan-300 hover:bg-cyan-500/25'
              }`}
            >
              Mode: {isSim ? 'Simulation' : 'Real Hardware'}
            </button>

            {/* Emergency Stop Button */}
            <button
              onClick={onToggleEstop}
              className={`flex items-center gap-1.5 rounded-lg px-3 py-1.5 text-xs font-bold transition ${
                isEstop
                  ? 'bg-amber-500 text-slate-950 hover:bg-amber-400'
                  : 'bg-rose-600 text-white hover:bg-rose-500'
              }`}
            >
              {isEstop ? (
                <>
                  <RotateCcw className="h-3.5 w-3.5" />
                  Reset E-Stop
                </>
              ) : (
                <>
                  <OctagonAlert className="h-3.5 w-3.5" />
                  Emergency Stop
                </>
              )}
            </button>

            {/* Auth Button */}
            {user ? (
              <button
                onClick={onLogout}
                className="flex items-center gap-1.5 rounded-lg border border-slate-700 bg-slate-800 px-3 py-1.5 text-xs font-medium text-slate-200 hover:bg-slate-700"
              >
                <LogOut className="h-3.5 w-3.5 text-slate-400" />
                <span>{user.username}</span>
              </button>
            ) : (
              <button
                onClick={onOpenLogin}
                className="flex items-center gap-1.5 rounded-lg bg-cyan-600 px-3 py-1.5 text-xs font-semibold text-white hover:bg-cyan-500"
              >
                <LogIn className="h-3.5 w-3.5" />
                <span>Admin Login</span>
              </button>
            )}
          </div>
        </header>

        {/* Emergency Stop Banner */}
        {isEstop && (
          <div className="flex items-center justify-between border-b border-rose-500/40 bg-rose-950/70 px-6 py-2.5 text-xs text-rose-200">
            <span className="font-semibold">
              EMERGENCY STOP ENGAGED: All water pumps, cleaning motors, and dispensers are locked off.
            </span>
            <button
              onClick={onToggleEstop}
              className="rounded bg-rose-600 px-2.5 py-1 font-semibold text-white hover:bg-rose-500"
            >
              Reset System
            </button>
          </div>
        )}

        <main className="flex-1 p-4 lg:p-6">{children}</main>
      </div>
    </div>
  )
}

