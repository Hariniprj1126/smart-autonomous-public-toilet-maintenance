import React, { useEffect, useState } from 'react'
import { AlertTriangle, Check, CheckCircle2, Trash2 } from 'lucide-react'
import { api } from '../api/client'

export default function MaintenanceAlerts({ snapshot, onRequireAuth }) {
  const [alerts, setAlerts] = useState([])
  const [wasteLogs, setWasteLogs] = useState([])
  const [filter, setFilter] = useState('all')
  const [notes, setNotes] = useState('')
  const [feedback, setFeedback] = useState('')

  const loadData = async () => {
    try {
      const [al, wl] = await Promise.all([
        api.getAlerts('esp32-unit-01', filter),
        api.getWasteLogs('esp32-unit-01'),
      ])
      setAlerts(al)
      setWasteLogs(wl)
    } catch {
      // ignore
    }
  }

  useEffect(() => {
    loadData()
  }, [filter, snapshot?.active_alerts_count])

  const handleAlertAction = async (id, status) => {
    try {
      await api.updateAlert(id, status)
      setFeedback(`Alert #${id} marked ${status}.`)
      loadData()
    } catch (err) {
      if (err.status === 401) onRequireAuth()
      else setFeedback(err.message)
    }
  }

  const handleCollectWaste = async (e) => {
    e.preventDefault()
    try {
      await api.collectWaste('esp32-unit-01', notes)
      setNotes('')
      setFeedback('Waste collection recorded and dustbin capacity reset.')
      loadData()
    } catch (err) {
      if (err.status === 401) onRequireAuth()
      else setFeedback(err.message)
    }
  }

  const sevStyle = {
    critical: 'border-rose-500/40 bg-rose-500/15 text-rose-300',
    warning: 'border-amber-500/40 bg-amber-500/15 text-amber-300',
    info: 'border-cyan-500/40 bg-cyan-500/15 text-cyan-300',
  }

  return (
    <div className="space-y-6">
      {feedback && (
        <div className="rounded-xl border border-cyan-500/30 bg-cyan-500/10 px-4 py-2.5 text-xs text-cyan-200">
          {feedback}
        </div>
      )}

      {/* Alerts Section */}
      <div className="rounded-xl border border-slate-800 bg-slate-900/70 p-5">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <div className="flex items-center gap-2">
            <AlertTriangle className="h-5 w-5 text-amber-400" />
            <h3 className="text-base font-semibold text-white">Maintenance & Fault Alerts</h3>
          </div>
          <div className="flex gap-2">
            {['all', 'active', 'acknowledged', 'resolved'].map((s) => (
              <button
                key={s}
                onClick={() => setFilter(s)}
                className={`rounded-lg px-3 py-1.5 text-xs font-medium capitalize ${
                  filter === s
                    ? 'bg-cyan-600 text-white'
                    : 'border border-slate-700 bg-slate-800 text-slate-300'
                }`}
              >
                {s}
              </button>
            ))}
          </div>
        </div>

        <div className="mt-4 space-y-2.5">
          {alerts.length === 0 ? (
            <p className="py-6 text-center text-xs text-slate-400">No alerts match the selected filter.</p>
          ) : (
            alerts.map((al) => (
              <div
                key={al.id}
                className="flex flex-wrap items-center justify-between gap-3 rounded-xl border border-slate-800 bg-slate-950/60 p-4"
              >
                <div className="space-y-1">
                  <div className="flex items-center gap-2">
                    <span className={`rounded-full border px-2 py-0.5 text-[10px] font-bold uppercase ${sevStyle[al.severity]}`}>
                      {al.severity}
                    </span>
                    <span className="text-xs font-semibold uppercase text-slate-200">
                      {al.alert_type.replace('_', ' ')}
                    </span>
                    <span className="text-[11px] text-slate-500">
                      {new Date(al.created_at).toLocaleString()}
                    </span>
                  </div>
                  <p className="text-xs text-slate-300">{al.message}</p>
                </div>

                <div className="flex items-center gap-2">
                  {al.status === 'active' && (
                    <button
                      onClick={() => handleAlertAction(al.id, 'acknowledged')}
                      className="flex items-center gap-1 rounded-lg border border-amber-500/40 bg-amber-500/10 px-2.5 py-1 text-xs font-medium text-amber-300 hover:bg-amber-500/20"
                    >
                      <Check className="h-3 w-3" /> Acknowledge
                    </button>
                  )}
                  {al.status !== 'resolved' ? (
                    <button
                      onClick={() => handleAlertAction(al.id, 'resolved')}
                      className="flex items-center gap-1 rounded-lg border border-emerald-500/40 bg-emerald-500/10 px-2.5 py-1 text-xs font-medium text-emerald-300 hover:bg-emerald-500/20"
                    >
                      <CheckCircle2 className="h-3 w-3" /> Resolve
                    </button>
                  ) : (
                    <span className="rounded-full bg-emerald-500/10 px-2.5 py-1 text-[11px] text-emerald-400">
                      Resolved ({al.resolved_by || 'auto'})
                    </span>
                  )}
                </div>
              </div>
            ))
          )}
        </div>
      </div>

      {/* Waste Collection Tracking */}
      <div className="grid grid-cols-1 gap-6 lg:grid-cols-3">
        <div className="rounded-xl border border-slate-800 bg-slate-900/70 p-5">
          <div className="flex items-center gap-2">
            <Trash2 className="h-5 w-5 text-amber-400" />
            <h3 className="text-sm font-semibold text-white">Log Waste Collection</h3>
          </div>
          <p className="mt-1 text-xs text-slate-400">
            Current dustbin fill: {snapshot?.latest_reading?.dustbin_fill_pct?.toFixed(1) ?? 0}%
          </p>
          <form onSubmit={handleCollectWaste} className="mt-4 space-y-3">
            <input
              type="text"
              placeholder="Collection notes (e.g. Bin sanitized & liner replaced)"
              value={notes}
              onChange={(e) => setNotes(e.target.value)}
              className="w-full rounded-lg border border-slate-700 bg-slate-950 px-3 py-2 text-xs text-white focus:border-cyan-500 focus:outline-none"
            />
            <button
              type="submit"
              className="w-full rounded-lg bg-amber-600 px-3 py-2 text-xs font-semibold text-white hover:bg-amber-500"
            >
              Mark Dustbin Emptied
            </button>
          </form>
        </div>

        <div className="rounded-xl border border-slate-800 bg-slate-900/70 p-5 lg:col-span-2">
          <h3 className="mb-3 text-sm font-semibold text-white">Waste Collection History</h3>
          <div className="overflow-x-auto">
            <table className="w-full text-left text-xs">
              <thead>
                <tr className="border-b border-slate-800 text-slate-400">
                  <th className="pb-2 pr-4">Collected At</th>
                  <th className="pb-2 pr-4">Fill Level Before</th>
                  <th className="pb-2 pr-4">Collected By</th>
                  <th className="pb-2">Notes</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-800/70">
                {wasteLogs.map((w) => (
                  <tr key={w.id}>
                    <td className="py-2.5 pr-4 text-slate-300">{new Date(w.collected_at).toLocaleString()}</td>
                    <td className="py-2.5 pr-4 font-semibold text-amber-300">{w.fill_level_before_pct}%</td>
                    <td className="py-2.5 pr-4 text-slate-300">{w.collected_by}</td>
                    <td className="py-2.5 text-slate-400">{w.notes || '-'}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>
      </div>
    </div>
  )
}

