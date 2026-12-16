import React, { useEffect, useState } from 'react'
import { CheckCircle2, Clock, Play, ShieldAlert, Sparkles, XCircle } from 'lucide-react'
import { api } from '../api/client'

export default function CleaningManagement({ snapshot, onTriggerClean, actionMessage }) {
  const [history, setHistory] = useState([])
  const [loading, setLoading] = useState(false)
  const device = snapshot?.device
  const config = snapshot?.config
  const latestClean = snapshot?.cleaning_status
  const isOccupied = snapshot?.latest_reading?.occupied

  const loadHistory = async () => {
    try {
      const data = await api.getCleaningHistory('esp32-unit-01')
      setHistory(data)
    } catch {
      // ignore
    }
  }

  useEffect(() => {
    loadHistory()
  }, [latestClean?.id, latestClean?.status])

  const handleRun = async (failTest = false) => {
    setLoading(true)
    await onTriggerClean(failTest)
    await loadHistory()
    setLoading(false)
  }

  const badgeStyle = (status) => {
    switch (status) {
      case 'Completed':
        return 'bg-emerald-500/15 text-emerald-300 border-emerald-500/30'
      case 'In Progress':
        return 'bg-cyan-500/15 text-cyan-300 border-cyan-500/30'
      case 'Pending':
        return 'bg-amber-500/15 text-amber-300 border-amber-500/30'
      default:
        return 'bg-rose-500/15 text-rose-300 border-rose-500/30'
    }
  }

  return (
    <div className="space-y-6">
      {actionMessage && (
        <div
          className={`rounded-xl border px-4 py-3 text-sm ${
            actionMessage.type === 'error'
              ? 'border-rose-500/40 bg-rose-500/10 text-rose-200'
              : 'border-emerald-500/40 bg-emerald-500/10 text-emerald-200'
          }`}
        >
          {actionMessage.text}
        </div>
      )}

      {/* Control Panel */}
      <div className="grid grid-cols-1 gap-4 lg:grid-cols-3">
        <div className="rounded-xl border border-slate-800 bg-slate-900/70 p-5 lg:col-span-2">
          <div className="flex flex-wrap items-center justify-between gap-3">
            <div>
              <h3 className="text-base font-semibold text-white">Autonomous & Manual Cleaning Control</h3>
              <p className="mt-1 text-xs text-slate-400">
                Safety interlock prevents pump activation whenever human occupancy is detected or tank is low.
                Completion requires both water flow and floor moisture verification.
              </p>
            </div>
            <div className="flex flex-wrap gap-2">
              <button
                onClick={() => handleRun(false)}
                disabled={loading}
                className="flex items-center gap-2 rounded-lg bg-cyan-600 px-4 py-2 text-xs font-semibold text-white transition hover:bg-cyan-500 disabled:opacity-50"
              >
                <Play className="h-3.5 w-3.5" />
                Start Manual Clean
              </button>
              {device?.operation_mode === 'simulation' && (
                <button
                  onClick={() => handleRun(true)}
                  disabled={loading}
                  className="flex items-center gap-2 rounded-lg border border-amber-500/40 bg-amber-500/10 px-3 py-2 text-xs font-semibold text-amber-300 hover:bg-amber-500/20"
                >
                  <ShieldAlert className="h-3.5 w-3.5" />
                  Test Verification Failure
                </button>
              )}
            </div>
          </div>

          <div className="mt-5 grid grid-cols-2 gap-3 sm:grid-cols-4">
            <div className="rounded-lg border border-slate-800 bg-slate-950/60 p-3">
              <p className="text-[11px] text-slate-400">Usage Counter</p>
              <p className="mt-1 text-lg font-bold text-white">
                {device?.users_since_last_clean ?? 0} / {config?.usage_cleaning_threshold ?? 10}
              </p>
            </div>
            <div className="rounded-lg border border-slate-800 bg-slate-950/60 p-3">
              <p className="text-[11px] text-slate-400">Occupancy Interlock</p>
              <p className={`mt-1 text-lg font-bold ${isOccupied ? 'text-rose-400' : 'text-emerald-400'}`}>
                {isOccupied ? 'LOCKED' : 'SAFE'}
              </p>
            </div>
            <div className="rounded-lg border border-slate-800 bg-slate-950/60 p-3">
              <p className="text-[11px] text-slate-400">Auto Trigger</p>
              <p className="mt-1 text-lg font-bold text-cyan-300">
                {config?.auto_cleaning_enabled ? 'Enabled' : 'Disabled'}
              </p>
            </div>
            <div className="rounded-lg border border-slate-800 bg-slate-950/60 p-3">
              <p className="text-[11px] text-slate-400">Current Cycle</p>
              <p className="mt-1 text-lg font-bold text-white">{latestClean?.status || 'Idle'}</p>
            </div>
          </div>
        </div>

        {/* Latest Cycle Verification Card */}
        <div className="rounded-xl border border-slate-800 bg-slate-900/70 p-5">
          <div className="flex items-center gap-2">
            <Sparkles className="h-4 w-4 text-cyan-400" />
            <h3 className="text-sm font-semibold text-white">Latest Verification Result</h3>
          </div>
          <div className="mt-4 space-y-2.5 text-xs">
            <div className="flex items-center justify-between">
              <span className="text-slate-400">Status</span>
              <span className={`rounded-full border px-2.5 py-0.5 font-semibold ${badgeStyle(latestClean?.status)}`}>
                {latestClean?.status || 'Idle'}
              </span>
            </div>
            <div className="flex items-center justify-between">
              <span className="text-slate-400">Flow Sensor Verified</span>
              {latestClean?.flow_verified ? (
                <span className="flex items-center gap-1 text-emerald-400">
                  <CheckCircle2 className="h-3.5 w-3.5" /> Yes
                </span>
              ) : (
                <span className="flex items-center gap-1 text-slate-400">
                  <Clock className="h-3.5 w-3.5" /> {latestClean?.status === 'Failed' ? 'No' : 'Pending'}
                </span>
              )}
            </div>
            <div className="flex items-center justify-between">
              <span className="text-slate-400">Floor Moisture Verified</span>
              {latestClean?.moisture_verified ? (
                <span className="flex items-center gap-1 text-emerald-400">
                  <CheckCircle2 className="h-3.5 w-3.5" /> Yes
                </span>
              ) : (
                <span className="flex items-center gap-1 text-slate-400">
                  <Clock className="h-3.5 w-3.5" /> {latestClean?.status === 'Failed' ? 'No' : 'Pending'}
                </span>
              )}
            </div>
            <p className="rounded-lg border border-slate-800 bg-slate-950/70 p-2.5 text-[11px] text-slate-300">
              {latestClean?.failure_reason || latestClean?.verification_notes || 'Awaiting cleaning cycle execution.'}
            </p>
          </div>
        </div>
      </div>

      {/* Cleaning History Table */}
      <div className="rounded-xl border border-slate-800 bg-slate-900/70 p-5">
        <h3 className="mb-4 text-sm font-semibold text-white">Cleaning Cycle History & Verification Logs</h3>
        <div className="overflow-x-auto">
          <table className="w-full text-left text-xs">
            <thead>
              <tr className="border-b border-slate-800 text-slate-400">
                <th className="pb-3 pr-4">ID</th>
                <th className="pb-3 pr-4">Started At</th>
                <th className="pb-3 pr-4">Trigger</th>
                <th className="pb-3 pr-4">Status</th>
                <th className="pb-3 pr-4">Duration</th>
                <th className="pb-3 pr-4">Water Used</th>
                <th className="pb-3 pr-4">Verification</th>
                <th className="pb-3">Notes / Failure Reason</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-800/70">
              {history.map((c) => (
                <tr key={c.id} className="hover:bg-slate-800/30">
                  <td className="py-3 pr-4 font-mono text-slate-300">#{c.id}</td>
                  <td className="py-3 pr-4 text-slate-300">
                    {new Date(c.started_at).toLocaleString()}
                  </td>
                  <td className="py-3 pr-4 capitalize text-slate-300">{c.trigger_type.replace('_', ' ')}</td>
                  <td className="py-3 pr-4">
                    <span className={`rounded-full border px-2 py-0.5 font-semibold ${badgeStyle(c.status)}`}>
                      {c.status}
                    </span>
                  </td>
                  <td className="py-3 pr-4 text-slate-300">{c.duration_seconds}s</td>
                  <td className="py-3 pr-4 text-slate-300">{c.water_used_liters} L</td>
                  <td className="py-3 pr-4">
                    {c.flow_verified && c.moisture_verified ? (
                      <span className="inline-flex items-center gap-1 text-emerald-400">
                        <CheckCircle2 className="h-3.5 w-3.5" /> Dual Verified
                      </span>
                    ) : (
                      <span className="inline-flex items-center gap-1 text-rose-400">
                        <XCircle className="h-3.5 w-3.5" /> Unverified
                      </span>
                    )}
                  </td>
                  <td className="py-3 text-slate-400">{c.failure_reason || c.verification_notes || '-'}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </div>
    </div>
  )
}

