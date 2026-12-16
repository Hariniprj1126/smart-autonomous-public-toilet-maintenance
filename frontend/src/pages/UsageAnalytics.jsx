import React, { useEffect, useState } from 'react'
import {
  Bar,
  BarChart,
  CartesianGrid,
  Legend,
  Line,
  LineChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from 'recharts'
import { Calendar, Clock, Sparkles, Users } from 'lucide-react'
import { api } from '../api/client'
import MetricCard from '../components/MetricCard'

export default function UsageAnalytics() {
  const [data, setData] = useState(null)
  const [days, setDays] = useState(14)

  useEffect(() => {
    api.getUsageAnalytics('esp32-unit-01', days).then(setData).catch(() => {})
  }, [days])

  const summary = data?.summary || {}

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h3 className="text-base font-semibold text-white">Restroom Usage & Sanitation Analytics</h3>
          <p className="text-xs text-slate-400">Daily footfall, weekly trends, peak-hour distribution & cleaning cadence</p>
        </div>
        <div className="flex gap-2">
          {[7, 14, 30].map((d) => (
            <button
              key={d}
              onClick={() => setDays(d)}
              className={`rounded-lg px-3 py-1.5 text-xs font-semibold transition ${
                days === d
                  ? 'bg-cyan-600 text-white'
                  : 'border border-slate-700 bg-slate-900 text-slate-300 hover:bg-slate-800'
              }`}
            >
              {d} Days
            </button>
          ))}
        </div>
      </div>

      <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 xl:grid-cols-4">
        <MetricCard
          title={`Users (${days}d)`}
          value={summary.total_users_window ?? 0}
          subtitle={`Avg ${summary.avg_daily_users ?? 0} users/day`}
          icon={Users}
          accent="cyan"
        />
        <MetricCard
          title="Monthly Projection"
          value={summary.monthly_projected_users ?? 0}
          subtitle="Estimated 30-day volume"
          icon={Calendar}
          accent="violet"
        />
        <MetricCard
          title="Peak Usage Window"
          value={summary.peak_hour_window || 'N/A'}
          subtitle="Highest hourly footfall"
          icon={Clock}
          accent="amber"
        />
        <MetricCard
          title={`Cleaning Cycles (${days}d)`}
          value={summary.total_cleanings_window ?? 0}
          subtitle="Automated + Manual washes"
          icon={Sparkles}
          accent="emerald"
        />
      </div>

      <div className="grid grid-cols-1 gap-6 lg:grid-cols-2">
        {/* Daily Usage Chart */}
        <div className="rounded-xl border border-slate-800 bg-slate-900/70 p-5">
          <h4 className="mb-4 text-sm font-semibold text-white">Daily User Footfall</h4>
          <div className="h-64">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={data?.daily_usage || []}>
                <CartesianGrid strokeDasharray="3 3" stroke="#1e293b" />
                <XAxis dataKey="date" stroke="#64748b" fontSize={11} />
                <YAxis stroke="#64748b" fontSize={11} />
                <Tooltip contentStyle={{ backgroundColor: '#0f172a', borderColor: '#334155', fontSize: 12 }} />
                <Bar dataKey="users" name="Users" fill="#06b6d4" radius={[4, 4, 0, 0]} />
              </BarChart>
            </ResponsiveContainer>
          </div>
        </div>

        {/* Peak Hour Analysis */}
        <div className="rounded-xl border border-slate-800 bg-slate-900/70 p-5">
          <h4 className="mb-4 text-sm font-semibold text-white">Peak-Hour Usage Distribution (24h)</h4>
          <div className="h-64">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={data?.peak_hours || []}>
                <CartesianGrid strokeDasharray="3 3" stroke="#1e293b" />
                <XAxis dataKey="hour" stroke="#64748b" fontSize={10} interval={2} />
                <YAxis stroke="#64748b" fontSize={11} />
                <Tooltip contentStyle={{ backgroundColor: '#0f172a', borderColor: '#334155', fontSize: 12 }} />
                <Bar dataKey="users" name="Total Visitors" fill="#8b5cf6" radius={[4, 4, 0, 0]} />
              </BarChart>
            </ResponsiveContainer>
          </div>
        </div>

        {/* Weekly Trends */}
        <div className="rounded-xl border border-slate-800 bg-slate-900/70 p-5">
          <h4 className="mb-4 text-sm font-semibold text-white">Weekly Usage Trends</h4>
          <div className="h-64">
            <ResponsiveContainer width="100%" height="100%">
              <LineChart data={data?.weekly_trends || []}>
                <CartesianGrid strokeDasharray="3 3" stroke="#1e293b" />
                <XAxis dataKey="week" stroke="#64748b" fontSize={11} />
                <YAxis stroke="#64748b" fontSize={11} />
                <Tooltip contentStyle={{ backgroundColor: '#0f172a', borderColor: '#334155', fontSize: 12 }} />
                <Line type="monotone" dataKey="users" name="Weekly Users" stroke="#34d399" strokeWidth={2.5} />
              </LineChart>
            </ResponsiveContainer>
          </div>
        </div>

        {/* Cleaning Frequency Analysis */}
        <div className="rounded-xl border border-slate-800 bg-slate-900/70 p-5">
          <h4 className="mb-4 text-sm font-semibold text-white">Daily Cleaning Frequency (Completed vs Failed)</h4>
          <div className="h-64">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={data?.cleaning_frequency || []}>
                <CartesianGrid strokeDasharray="3 3" stroke="#1e293b" />
                <XAxis dataKey="date" stroke="#64748b" fontSize={11} />
                <YAxis stroke="#64748b" fontSize={11} />
                <Tooltip contentStyle={{ backgroundColor: '#0f172a', borderColor: '#334155', fontSize: 12 }} />
                <Legend wrapperStyle={{ fontSize: 11 }} />
                <Bar dataKey="completed" name="Completed" stackId="a" fill="#10b981" />
                <Bar dataKey="failed" name="Failed" stackId="a" fill="#f43f5e" />
              </BarChart>
            </ResponsiveContainer>
          </div>
        </div>
      </div>
    </div>
  )
}

