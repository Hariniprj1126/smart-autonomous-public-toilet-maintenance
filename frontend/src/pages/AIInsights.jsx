import React, { useEffect, useState } from 'react'
import {
  Area,
  AreaChart,
  CartesianGrid,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from 'recharts'
import { Brain, CheckCircle2, RefreshCw, ShieldAlert, Sparkles } from 'lucide-react'
import { api } from '../api/client'
import MetricCard from '../components/MetricCard'

export default function AIInsights() {
  const [insights, setInsights] = useState(null)
  const [loading, setLoading] = useState(false)

  const loadInsights = async () => {
    setLoading(true)
    try {
      const data = await api.getAiInsights('esp32-unit-01')
      setInsights(data)
    } catch {
      // ignore
    } finally {
      setLoading(false)
    }
  }

  useEffect(() => {
    loadInsights()
  }, [])

  const cleanPred = insights?.cleaning_prediction || {}
  const efficiency = insights?.cleaning_efficiency || {}
  const anomalies = insights?.anomalies || {}

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h3 className="text-base font-semibold text-white">AI Predictive Maintenance & Anomaly Detection</h3>
          <p className="text-xs text-slate-400">
            Powered by RandomForestRegressor & IsolationForest ({insights?.model_metadata?.training_samples ?? 0} historical samples)
          </p>
        </div>
        <button
          onClick={loadInsights}
          disabled={loading}
          className="flex items-center gap-1.5 rounded-lg bg-cyan-600 px-3.5 py-2 text-xs font-semibold text-white hover:bg-cyan-500 disabled:opacity-50"
        >
          <RefreshCw className={`h-3.5 w-3.5 ${loading ? 'animate-spin' : ''}`} />
          Recompute AI Models
        </button>
      </div>

      <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 xl:grid-cols-4">
        <MetricCard
          title="Next Predicted Clean"
          value={cleanPred.eta_minutes === 0 ? 'Immediate' : `~${cleanPred.eta_minutes ?? '--'} min`}
          subtitle={cleanPred.reason}
          icon={Sparkles}
          accent={cleanPred.urgency === 'immediate' || cleanPred.urgency === 'high' ? 'rose' : 'cyan'}
        />
        <MetricCard
          title="Cleaning Success Rate"
          value={`${efficiency.success_rate_pct ?? 100}%`}
          subtitle={`Dual-verified: ${efficiency.verified_rate_pct ?? 100}%`}
          icon={CheckCircle2}
          accent="emerald"
        />
        <MetricCard
          title="Avg Water / Wash"
          value={`${efficiency.avg_water_liters ?? 0} L`}
          subtitle={`Avg duration: ${efficiency.avg_duration_sec ?? 0}s`}
          icon={Brain}
          accent="violet"
        />
        <MetricCard
          title="Anomaly Status"
          value={anomalies.is_anomalous ? 'Abnormal' : 'Normal'}
          subtitle={`${anomalies.total_detected_window ?? 0} anomalies in recent window`}
          icon={ShieldAlert}
          accent={anomalies.is_anomalous ? 'rose' : 'emerald'}
        />
      </div>

      {/* 12h Usage Forecast Chart */}
      <div className="rounded-xl border border-slate-800 bg-slate-900/70 p-5">
        <h4 className="mb-1 text-sm font-semibold text-white">Predicted Hourly Footfall (Next 12 Hours)</h4>
        <p className="mb-4 text-xs text-slate-400">Forecasted by Scikit-learn RandomForestRegressor</p>
        <div className="h-64">
          <ResponsiveContainer width="100%" height="100%">
            <AreaChart data={insights?.usage_predictions_next_12h || []}>
              <defs>
                <linearGradient id="aiGrad" x1="0" y1="0" x2="0" y2="1">
                  <stop offset="5%" stopColor="#8b5cf6" stopOpacity={0.4} />
                  <stop offset="95%" stopColor="#8b5cf6" stopOpacity={0} />
                </linearGradient>
              </defs>
              <CartesianGrid strokeDasharray="3 3" stroke="#1e293b" />
              <XAxis dataKey="hour_label" stroke="#64748b" fontSize={11} />
              <YAxis stroke="#64748b" fontSize={11} />
              <Tooltip contentStyle={{ backgroundColor: '#0f172a', borderColor: '#334155', fontSize: 12 }} />
              <Area
                type="monotone"
                dataKey="predicted_users"
                name="Predicted Users"
                stroke="#a78bfa"
                fill="url(#aiGrad)"
                strokeWidth={2.5}
              />
            </AreaChart>
          </ResponsiveContainer>
        </div>
      </div>

      <div className="grid grid-cols-1 gap-6 lg:grid-cols-2">
        {/* Maintenance Recommendations */}
        <div className="rounded-xl border border-slate-800 bg-slate-900/70 p-5">
          <h4 className="mb-3 text-sm font-semibold text-white">AI Maintenance Recommendations</h4>
          <div className="space-y-3">
            {(insights?.recommendations || []).map((rec, idx) => (
              <div key={idx} className="rounded-xl border border-slate-800 bg-slate-950/60 p-3.5 text-xs">
                <div className="flex items-center justify-between">
                  <span className="font-semibold text-white">{rec.title}</span>
                  <span className="rounded-full bg-cyan-500/15 px-2 py-0.5 text-[10px] font-bold uppercase text-cyan-300">
                    {rec.priority}
                  </span>
                </div>
                <p className="mt-1 text-slate-400">{rec.detail}</p>
              </div>
            ))}
          </div>
        </div>

        {/* Anomaly Detection Events */}
        <div className="rounded-xl border border-slate-800 bg-slate-900/70 p-5">
          <h4 className="mb-3 text-sm font-semibold text-white">IsolationForest Anomaly Log</h4>
          <div className="space-y-2.5">
            {(anomalies.events || []).length === 0 ? (
              <p className="text-xs text-slate-400">No abnormal sensor vectors detected.</p>
            ) : (
              anomalies.events.map((ev) => (
                <div
                  key={ev.reading_id}
                  className="rounded-xl border border-amber-500/25 bg-amber-500/5 p-3 text-xs"
                >
                  <div className="flex items-center justify-between">
                    <span className="font-semibold text-amber-300">{ev.description}</span>
                    <span className="font-mono text-[10px] text-slate-400">score: {ev.score}</span>
                  </div>
                  <p className="mt-1 text-[11px] text-slate-400">
                    {new Date(ev.timestamp).toLocaleString()}
                  </p>
                </div>
              ))
            )}
          </div>
        </div>
      </div>
    </div>
  )
}

