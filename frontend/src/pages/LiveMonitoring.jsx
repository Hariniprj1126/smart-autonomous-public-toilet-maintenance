import React, { useEffect, useState } from 'react'
import {
  Area,
  AreaChart,
  CartesianGrid,
  Line,
  LineChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from 'recharts'
import { Activity, Droplets, Thermometer, User, Wind } from 'lucide-react'
import { api } from '../api/client'

export default function LiveMonitoring({ snapshot }) {
  const [history, setHistory] = useState([])
  const reading = snapshot?.latest_reading

  useEffect(() => {
    api.getSensorHistory('esp32-unit-01', 35).then(setHistory).catch(() => {})
  }, [])

  useEffect(() => {
    if (!reading) return
    setHistory((prev) => {
      if (prev.length && prev[prev.length - 1].id === reading.id) return prev
      const next = [...prev, reading]
      return next.slice(-40)
    })
  }, [reading])

  const chartData = history.map((r) => ({
    time: new Date(r.timestamp).toLocaleTimeString([], { hour: '2-digit', minute: '2-digit', second: '2-digit' }),
    gas_ppm: r.gas_ppm,
    water_tank_pct: r.water_tank_pct,
    dustbin_fill_pct: r.dustbin_fill_pct,
    floor_moisture_pct: r.floor_moisture_pct,
    water_flow_lpm: r.water_flow_lpm,
    occupied: r.occupied ? 1 : 0,
  }))

  return (
    <div className="space-y-6">
      {/* Live Sensor Telemetry Strip */}
      <div className="grid grid-cols-2 gap-4 md:grid-cols-5">
        <div className="rounded-xl border border-slate-800 bg-slate-900/70 p-4">
          <div className="flex items-center gap-2 text-xs text-slate-400">
            <User className="h-4 w-4 text-cyan-400" />
            <span>PIR / IR Presence</span>
          </div>
          <p className="mt-2 text-xl font-bold text-white">
            {reading?.occupied ? 'OCCUPIED' : 'VACANT'}
          </p>
          <p className="text-xs text-slate-400">Inside: {reading?.occupancy_count_inside ?? 0}</p>
        </div>

        <div className="rounded-xl border border-slate-800 bg-slate-900/70 p-4">
          <div className="flex items-center gap-2 text-xs text-slate-400">
            <Wind className="h-4 w-4 text-emerald-400" />
            <span>MQ-135 Gas</span>
          </div>
          <p className="mt-2 text-xl font-bold text-white">{reading?.gas_ppm?.toFixed(1) ?? 0} ppm</p>
          <p className="text-xs text-slate-400">{reading?.air_quality_status || 'Good'}</p>
        </div>

        <div className="rounded-xl border border-slate-800 bg-slate-900/70 p-4">
          <div className="flex items-center gap-2 text-xs text-slate-400">
            <Droplets className="h-4 w-4 text-sky-400" />
            <span>Tank / Flow</span>
          </div>
          <p className="mt-2 text-xl font-bold text-white">
            {reading?.water_tank_pct?.toFixed(1) ?? 0}%
          </p>
          <p className="text-xs text-slate-400">Flow: {reading?.water_flow_lpm?.toFixed(2) ?? 0} L/min</p>
        </div>

        <div className="rounded-xl border border-slate-800 bg-slate-900/70 p-4">
          <div className="flex items-center gap-2 text-xs text-slate-400">
            <Activity className="h-4 w-4 text-amber-400" />
            <span>Floor Moisture</span>
          </div>
          <p className="mt-2 text-xl font-bold text-white">
            {reading?.floor_moisture_pct?.toFixed(1) ?? 0}%
          </p>
          <p className="text-xs text-slate-400">
            Leak Sensor: {reading?.water_leakage ? 'ALERT' : 'Dry'}
          </p>
        </div>

        <div className="rounded-xl border border-slate-800 bg-slate-900/70 p-4">
          <div className="flex items-center gap-2 text-xs text-slate-400">
            <Thermometer className="h-4 w-4 text-violet-400" />
            <span>Ambient Env</span>
          </div>
          <p className="mt-2 text-xl font-bold text-white">
            {reading?.temperature_c?.toFixed(1) ?? 24}°C
          </p>
          <p className="text-xs text-slate-400">Humidity: {reading?.humidity_pct?.toFixed(0) ?? 50}%</p>
        </div>
      </div>

      {/* Real-time Gas & Floor Moisture Stream */}
      <div className="grid grid-cols-1 gap-6 lg:grid-cols-2">
        <div className="rounded-xl border border-slate-800 bg-slate-900/70 p-5">
          <h3 className="text-sm font-semibold text-white">Real-Time Odor Gas Level (MQ-135 ppm)</h3>
          <p className="mb-4 text-xs text-slate-400">Updates live via WebSocket every 2 seconds</p>
          <div className="h-64">
            <ResponsiveContainer width="100%" height="100%">
              <AreaChart data={chartData}>
                <defs>
                  <linearGradient id="gasGrad" x1="0" y1="0" x2="0" y2="1">
                    <stop offset="5%" stopColor="#06b6d4" stopOpacity={0.35} />
                    <stop offset="95%" stopColor="#06b6d4" stopOpacity={0} />
                  </linearGradient>
                </defs>
                <CartesianGrid strokeDasharray="3 3" stroke="#1e293b" />
                <XAxis dataKey="time" stroke="#64748b" fontSize={11} />
                <YAxis stroke="#64748b" fontSize={11} />
                <Tooltip
                  contentStyle={{ backgroundColor: '#0f172a', borderColor: '#334155', fontSize: 12 }}
                />
                <Area
                  type="monotone"
                  dataKey="gas_ppm"
                  name="Gas (ppm)"
                  stroke="#22d3ee"
                  fill="url(#gasGrad)"
                  strokeWidth={2}
                />
              </AreaChart>
            </ResponsiveContainer>
          </div>
        </div>

        <div className="rounded-xl border border-slate-800 bg-slate-900/70 p-5">
          <h3 className="text-sm font-semibold text-white">Water Tank, Dustbin & Floor Moisture (%)</h3>
          <p className="mb-4 text-xs text-slate-400">Ultrasonic HC-SR04 + floor verification telemetry</p>
          <div className="h-64">
            <ResponsiveContainer width="100%" height="100%">
              <LineChart data={chartData}>
                <CartesianGrid strokeDasharray="3 3" stroke="#1e293b" />
                <XAxis dataKey="time" stroke="#64748b" fontSize={11} />
                <YAxis domain={[0, 100]} stroke="#64748b" fontSize={11} />
                <Tooltip
                  contentStyle={{ backgroundColor: '#0f172a', borderColor: '#334155', fontSize: 12 }}
                />
                <Line
                  type="monotone"
                  dataKey="water_tank_pct"
                  name="Water Tank %"
                  stroke="#38bdf8"
                  dot={false}
                  strokeWidth={2}
                />
                <Line
                  type="monotone"
                  dataKey="dustbin_fill_pct"
                  name="Dustbin %"
                  stroke="#fbbf24"
                  dot={false}
                  strokeWidth={2}
                />
                <Line
                  type="monotone"
                  dataKey="floor_moisture_pct"
                  name="Floor Moisture %"
                  stroke="#34d399"
                  dot={false}
                  strokeWidth={2}
                />
              </LineChart>
            </ResponsiveContainer>
          </div>
        </div>
      </div>
    </div>
  )
}

