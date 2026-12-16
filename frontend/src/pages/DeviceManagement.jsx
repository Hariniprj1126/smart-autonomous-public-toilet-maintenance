import React, { useEffect, useState } from 'react'
import { Cpu, Power, Save, Settings, Wifi } from 'lucide-react'
import { api } from '../api/client'

export default function DeviceManagement({ snapshot, onToggleMode, onRequireAuth }) {
  const [config, setConfig] = useState(null)
  const [msg, setMsg] = useState('')
  const device = snapshot?.device
  const actuators = device?.actuator_state || {}
  const sensors = device?.sensor_health || {}

  useEffect(() => {
    api
      .getDeviceDetail('esp32-unit-01')
      .then((res) => setConfig(res.config))
      .catch(() => {})
  }, [])

  const handleActuatorToggle = async (actuator, currentState) => {
    try {
      await api.controlActuator('esp32-unit-01', actuator, !currentState)
      setMsg(`Actuator ${actuator} set to ${!currentState ? 'ON' : 'OFF'}.`)
    } catch (err) {
      if (err.status === 401) onRequireAuth()
      else setMsg(err.message)
    }
  }

  const handleSaveConfig = async (e) => {
    e.preventDefault()
    try {
      const updated = await api.updateConfig('esp32-unit-01', {
        usage_cleaning_threshold: Number(config.usage_cleaning_threshold),
        gas_threshold_ppm: Number(config.gas_threshold_ppm),
        air_freshener_ppm: Number(config.air_freshener_ppm),
        low_water_threshold_pct: Number(config.low_water_threshold_pct),
        dustbin_full_threshold_pct: Number(config.dustbin_full_threshold_pct),
        cleaning_duration_sec: Number(config.cleaning_duration_sec),
        cleaning_timeout_sec: Number(config.cleaning_timeout_sec),
        auto_cleaning_enabled: Boolean(config.auto_cleaning_enabled),
        auto_ventilation_enabled: Boolean(config.auto_ventilation_enabled),
        auto_freshener_enabled: Boolean(config.auto_freshener_enabled),
      })
      setConfig(updated)
      setMsg('Automation thresholds & safety timeouts saved.')
    } catch (err) {
      if (err.status === 401) onRequireAuth()
      else setMsg(err.message)
    }
  }

  return (
    <div className="space-y-6">
      {msg && (
        <div className="rounded-xl border border-cyan-500/30 bg-cyan-500/10 px-4 py-2.5 text-xs text-cyan-200">
          {msg}
        </div>
      )}

      {/* ESP32 Connection & Mode */}
      <div className="grid grid-cols-1 gap-6 lg:grid-cols-2">
        <div className="rounded-xl border border-slate-800 bg-slate-900/70 p-5">
          <div className="flex items-center justify-between">
            <div className="flex items-center gap-2">
              <Cpu className="h-5 w-5 text-cyan-400" />
              <h3 className="text-sm font-semibold text-white">ESP32 Controller Status</h3>
            </div>
            <button
              onClick={onToggleMode}
              className="rounded-lg border border-cyan-500/40 bg-cyan-500/10 px-3 py-1 text-xs font-semibold text-cyan-300 hover:bg-cyan-500/20"
            >
              Switch to {device?.operation_mode === 'simulation' ? 'Real Hardware' : 'Simulation'}
            </button>
          </div>
          <div className="mt-4 grid grid-cols-2 gap-3 text-xs">
            <div className="rounded-lg border border-slate-800 bg-slate-950/60 p-3">
              <span className="text-slate-400">Connection</span>
              <p className={`mt-1 font-bold ${device?.is_online ? 'text-emerald-400' : 'text-rose-400'}`}>
                {device?.is_online ? 'ONLINE' : 'DISCONNECTED'}
              </p>
            </div>
            <div className="rounded-lg border border-slate-800 bg-slate-950/60 p-3">
              <span className="text-slate-400">MQTT Broker</span>
              <p className="mt-1 flex items-center gap-1.5 font-bold text-slate-200">
                <Wifi className="h-3.5 w-3.5 text-cyan-400" />
                {device?.mqtt_connected ? 'Connected' : 'HTTP Fallback'}
              </p>
            </div>
            <div className="rounded-lg border border-slate-800 bg-slate-950/60 p-3">
              <span className="text-slate-400">Firmware</span>
              <p className="mt-1 font-mono text-slate-200">{device?.firmware_version}</p>
            </div>
            <div className="rounded-lg border border-slate-800 bg-slate-950/60 p-3">
              <span className="text-slate-400">Last Heartbeat</span>
              <p className="mt-1 text-slate-200">
                {device?.last_heartbeat ? new Date(device.last_heartbeat).toLocaleTimeString() : '-'}
              </p>
            </div>
          </div>

          <h4 className="mt-5 text-xs font-semibold uppercase tracking-wider text-slate-400">
            Sensor Array Diagnostics
          </h4>
          <div className="mt-2.5 grid grid-cols-3 gap-2 text-xs">
            {Object.entries(sensors).map(([name, status]) => (
              <div
                key={name}
                className={`flex items-center justify-between rounded-lg border px-2.5 py-1.5 ${
                  status === 'ok'
                    ? 'border-emerald-500/25 bg-emerald-500/5 text-emerald-300'
                    : 'border-rose-500/40 bg-rose-500/15 text-rose-300'
                }`}
              >
                <span className="truncate">{name}</span>
                <span className="font-bold uppercase">{status}</span>
              </div>
            ))}
          </div>
        </div>

        {/* Manual Actuator Control */}
        <div className="rounded-xl border border-slate-800 bg-slate-900/70 p-5">
          <div className="flex items-center gap-2">
            <Power className="h-5 w-5 text-emerald-400" />
            <h3 className="text-sm font-semibold text-white">Actuator & Relay Overrides</h3>
          </div>
          <p className="mt-1 text-xs text-slate-400">
            Water pump relay is protected by the occupancy safety interlock and E-Stop circuit.
          </p>
          <div className="mt-4 space-y-3">
            {[
              { id: 'water_pump', label: 'DC Water Pump (Relay CH1 - GPIO 26)' },
              { id: 'exhaust_fan', label: 'Exhaust Fan (Relay CH2 - GPIO 27)' },
              { id: 'dispenser_servo', label: 'Air Freshener Servo (GPIO 13)' },
              { id: 'buzzer', label: 'Warning Buzzer (GPIO 14)' },
            ].map((item) => {
              const active = Boolean(actuators[item.id])
              return (
                <div
                  key={item.id}
                  className="flex items-center justify-between rounded-xl border border-slate-800 bg-slate-950/60 px-4 py-3"
                >
                  <div>
                    <p className="text-xs font-semibold text-white">{item.label}</p>
                    <p className="text-[11px] text-slate-400">State: {active ? 'ENERGIZED' : 'IDLE'}</p>
                  </div>
                  <button
                    onClick={() => handleActuatorToggle(item.id, active)}
                    className={`rounded-lg px-3.5 py-1.5 text-xs font-bold transition ${
                      active
                        ? 'bg-emerald-600 text-white hover:bg-emerald-500'
                        : 'border border-slate-700 bg-slate-800 text-slate-300 hover:bg-slate-700'
                    }`}
                  >
                    {active ? 'Turn OFF' : 'Turn ON'}
                  </button>
                </div>
              )
            })}
          </div>
        </div>
      </div>

      {/* Automation & Safety Threshold Config */}
      {config && (
        <form onSubmit={handleSaveConfig} className="rounded-xl border border-slate-800 bg-slate-900/70 p-5">
          <div className="flex items-center justify-between">
            <div className="flex items-center gap-2">
              <Settings className="h-5 w-5 text-violet-400" />
              <h3 className="text-sm font-semibold text-white">Automation Thresholds & Safety Timeouts</h3>
            </div>
            <button
              type="submit"
              className="flex items-center gap-1.5 rounded-lg bg-cyan-600 px-4 py-2 text-xs font-semibold text-white hover:bg-cyan-500"
            >
              <Save className="h-3.5 w-3.5" /> Save Configuration
            </button>
          </div>

          <div className="mt-4 grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-4">
            {[
              { key: 'usage_cleaning_threshold', label: 'Usage Clean Threshold (users)' },
              { key: 'gas_threshold_ppm', label: 'Exhaust Fan Gas Threshold (ppm)' },
              { key: 'air_freshener_ppm', label: 'Freshener Spray Threshold (ppm)' },
              { key: 'low_water_threshold_pct', label: 'Low Water Lock Threshold (%)' },
              { key: 'dustbin_full_threshold_pct', label: 'Dustbin Full Alert (%)' },
              { key: 'cleaning_duration_sec', label: 'Wash Cycle Duration (sec)' },
              { key: 'cleaning_timeout_sec', label: 'Safety Cutoff Timeout (sec)' },
            ].map((field) => (
              <div key={field.key}>
                <label className="block text-xs text-slate-400">{field.label}</label>
                <input
                  type="number"
                  value={config[field.key]}
                  onChange={(e) => setConfig({ ...config, [field.key]: e.target.value })}
                  className="mt-1 w-full rounded-lg border border-slate-700 bg-slate-950 px-3 py-2 text-xs text-white focus:border-cyan-500 focus:outline-none"
                />
              </div>
            ))}
          </div>

          <div className="mt-4 flex flex-wrap gap-6 text-xs">
            {[
              { key: 'auto_cleaning_enabled', label: 'Autonomous Cleaning Enabled' },
              { key: 'auto_ventilation_enabled', label: 'Auto Exhaust Fan Enabled' },
              { key: 'auto_freshener_enabled', label: 'Auto Air Freshener Enabled' },
            ].map((chk) => (
              <label key={chk.key} className="flex items-center gap-2 text-slate-300">
                <input
                  type="checkbox"
                  checked={Boolean(config[chk.key])}
                  onChange={(e) => setConfig({ ...config, [chk.key]: e.target.checked })}
                  className="h-4 w-4 rounded border-slate-700 bg-slate-950 text-cyan-500"
                />
                {chk.label}
              </label>
            ))}
          </div>
        </form>
      )}
    </div>
  )
}

