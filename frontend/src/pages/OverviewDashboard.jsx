import React from 'react'
import {
  AlertTriangle,
  Droplets,
  Fan,
  Gauge,
  Sparkles,
  Trash2,
  UserCheck,
  Users,
  Wind,
} from 'lucide-react'
import MetricCard from '../components/MetricCard'

export default function OverviewDashboard({
  snapshot,
  onTriggerClean,
  onInjectScenario,
  onNavigate,
  actionMessage,
}) {
  const device = snapshot?.device
  const reading = snapshot?.latest_reading
  const cleaning = snapshot?.cleaning_status
  const alerts = snapshot?.active_alerts || []
  const actuators = device?.actuator_state || {}
  const isOccupied = reading?.occupied || false
  const isSim = device?.operation_mode !== 'hardware'

  const aqColors = {
    Good: 'text-emerald-400 bg-emerald-500/10 border-emerald-500/30',
    Moderate: 'text-amber-400 bg-amber-500/10 border-amber-500/30',
    Poor: 'text-orange-400 bg-orange-500/10 border-orange-500/30',
    Hazardous: 'text-rose-400 bg-rose-500/10 border-rose-500/30',
  }

  const cleanColors = {
    Completed: 'text-emerald-400 bg-emerald-500/10 border-emerald-500/30',
    'In Progress': 'text-cyan-400 bg-cyan-500/10 border-cyan-500/30',
    Pending: 'text-amber-400 bg-amber-500/10 border-amber-500/30',
    Failed: 'text-rose-400 bg-rose-500/10 border-rose-500/30',
    Idle: 'text-slate-300 bg-slate-800 border-slate-700',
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

      {/* Primary KPI Grid */}
      <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 xl:grid-cols-4">
        <MetricCard
          title="Total Users Today"
          value={device?.total_users_today ?? 0}
          subtitle={`${device?.users_since_last_clean ?? 0} / ${snapshot?.config?.usage_cleaning_threshold ?? 10} since last clean`}
          icon={Users}
          accent="cyan"
        />

        <MetricCard
          title="Current Occupancy"
          value={isOccupied ? 'Occupied' : 'Vacant'}
          subtitle={`${reading?.occupancy_count_inside ?? 0} person(s) detected inside`}
          icon={UserCheck}
          accent={isOccupied ? 'amber' : 'emerald'}
          badge={
            <span
              className={`inline-flex items-center gap-1.5 rounded-full border px-2.5 py-0.5 text-xs font-semibold ${
                isOccupied
                  ? 'border-amber-500/30 bg-amber-500/10 text-amber-300'
                  : 'border-emerald-500/30 bg-emerald-500/10 text-emerald-300'
              }`}
            >
              <span
                className={`h-2 w-2 rounded-full ${
                  isOccupied ? 'bg-amber-400 animate-pulse' : 'bg-emerald-400'
                }`}
              />
              {isOccupied ? 'Cleaning Interlock Active' : 'Ready for Autonomous Clean'}
            </span>
          }
        />

        <MetricCard
          title="Air Quality (MQ-135)"
          value={reading?.air_quality_status || 'Good'}
          subtitle={`${reading?.gas_ppm?.toFixed(0) ?? 0} ppm | Exhaust Fan: ${
            actuators.exhaust_fan ? 'ON' : 'OFF'
          }`}
          icon={Wind}
          accent={
            reading?.air_quality_status === 'Good'
              ? 'emerald'
              : reading?.air_quality_status === 'Moderate'
              ? 'amber'
              : 'rose'
          }
          badge={
            <span
              className={`inline-block rounded-full border px-2.5 py-0.5 text-xs font-semibold ${
                aqColors[reading?.air_quality_status || 'Good']
              }`}
            >
              Threshold: {snapshot?.config?.gas_threshold_ppm ?? 350} ppm
            </span>
          }
        />

        <MetricCard
          title="Cleaning Status"
          value={cleaning?.status || 'Idle'}
          subtitle={
            cleaning?.verification_notes ||
            cleaning?.failure_reason ||
            `Auto threshold: ${snapshot?.config?.usage_cleaning_threshold ?? 10} uses`
          }
          icon={Sparkles}
          accent={cleaning?.status === 'Failed' ? 'rose' : 'cyan'}
          badge={
            <span
              className={`inline-block rounded-full border px-2.5 py-0.5 text-xs font-semibold ${
                cleanColors[cleaning?.status || 'Idle']
              }`}
            >
              {cleaning?.trigger_type ? `Trigger: ${cleaning.trigger_type}` : 'Standby'}
            </span>
          }
        />
      </div>

      {/* Resource Gauges & Active Alerts */}
      <div className="grid grid-cols-1 gap-4 lg:grid-cols-3">
        {/* Water Tank */}
        <div className="rounded-xl border border-slate-800 bg-slate-900/70 p-5">
          <div className="flex items-center justify-between">
            <div className="flex items-center gap-2">
              <Droplets className="h-5 w-5 text-cyan-400" />
              <h3 className="text-sm font-semibold text-white">Water Tank Level</h3>
            </div>
            <span className="text-lg font-bold text-cyan-300">
              {reading?.water_tank_pct?.toFixed(1) ?? 0}%
            </span>
          </div>
          <div className="mt-3 h-3 w-full overflow-hidden rounded-full bg-slate-800">
            <div
              className={`h-full transition-all duration-500 ${
                (reading?.water_tank_pct ?? 100) <= (snapshot?.config?.low_water_threshold_pct ?? 20)
                  ? 'bg-rose-500'
                  : 'bg-cyan-500'
              }`}
              style={{ width: `${Math.min(100, reading?.water_tank_pct ?? 0)}%` }}
            />
          </div>
          <div className="mt-3 flex items-center justify-between text-xs text-slate-400">
            <span>HC-SR04 Distance: {reading?.water_tank_cm ?? 0} cm</span>
            <span>Leakage: {reading?.water_leakage ? 'DETECTED' : 'None'}</span>
          </div>
        </div>

        {/* Dustbin Capacity */}
        <div className="rounded-xl border border-slate-800 bg-slate-900/70 p-5">
          <div className="flex items-center justify-between">
            <div className="flex items-center gap-2">
              <Trash2 className="h-5 w-5 text-amber-400" />
              <h3 className="text-sm font-semibold text-white">Dustbin Capacity</h3>
            </div>
            <span className="text-lg font-bold text-amber-300">
              {reading?.dustbin_fill_pct?.toFixed(1) ?? 0}%
            </span>
          </div>
          <div className="mt-3 h-3 w-full overflow-hidden rounded-full bg-slate-800">
            <div
              className={`h-full transition-all duration-500 ${
                (reading?.dustbin_fill_pct ?? 0) >= (snapshot?.config?.dustbin_full_threshold_pct ?? 85)
                  ? 'bg-rose-500'
                  : 'bg-amber-500'
              }`}
              style={{ width: `${Math.min(100, reading?.dustbin_fill_pct ?? 0)}%` }}
            />
          </div>
          <div className="mt-3 flex items-center justify-between text-xs text-slate-400">
            <span>HC-SR04 Distance: {reading?.dustbin_cm ?? 0} cm</span>
            <span>Floor Moisture: {reading?.floor_moisture_pct?.toFixed(1) ?? 0}%</span>
          </div>
        </div>

        {/* Active Actuators */}
        <div className="rounded-xl border border-slate-800 bg-slate-900/70 p-5">
          <div className="flex items-center justify-between">
            <div className="flex items-center gap-2">
              <Gauge className="h-5 w-5 text-emerald-400" />
              <h3 className="text-sm font-semibold text-white">Live Hardware Actuators</h3>
            </div>
            <span className="text-xs text-slate-400">{device?.operation_mode?.toUpperCase()}</span>
          </div>
          <div className="mt-4 grid grid-cols-2 gap-2.5 text-xs">
            {[
              { label: 'Water Pump', active: actuators.water_pump },
              { label: 'Exhaust Fan', active: actuators.exhaust_fan },
              { label: 'Freshener Servo', active: actuators.dispenser_servo },
              { label: 'Alert Buzzer', active: actuators.buzzer },
            ].map((item) => (
              <div
                key={item.label}
                className={`flex items-center justify-between rounded-lg border px-3 py-2 ${
                  item.active
                    ? 'border-emerald-500/40 bg-emerald-500/10 text-emerald-300'
                    : 'border-slate-800 bg-slate-950/60 text-slate-400'
                }`}
              >
                <span>{item.label}</span>
                <span className="font-bold">{item.active ? 'ON' : 'OFF'}</span>
              </div>
            ))}
          </div>
        </div>
      </div>

      {/* Quick Actions & Active Alerts */}
      <div className="grid grid-cols-1 gap-4 lg:grid-cols-2">
        {/* Simulation & Quick Control */}
        <div className="rounded-xl border border-slate-800 bg-slate-900/70 p-5">
          <div className="flex items-center justify-between">
            <h3 className="text-sm font-semibold text-white">Quick Controls & Scenario Simulator</h3>
            <button
              onClick={() => onTriggerClean(false)}
              className="rounded-lg bg-cyan-600 px-3 py-1.5 text-xs font-semibold text-white hover:bg-cyan-500"
            >
              Start Verified Wash
            </button>
          </div>
          <p className="mt-1 text-xs text-slate-400">
            {isSim
              ? 'Test safety interlocks and autonomous responses instantaneously in Simulation Mode.'
              : 'Switch to Simulation Mode in the top bar to inject synthetic test scenarios.'}
          </p>
          <div className="mt-4 flex flex-wrap gap-2">
            {[
              { id: 'person_enter', label: '+ Person Enter' },
              { id: 'person_exit', label: '- Person Exit' },
              { id: 'odor_spike', label: 'Simulate Odor Spike' },
              { id: 'low_water', label: 'Simulate Low Water' },
              { id: 'dustbin_full', label: 'Simulate Dustbin Full' },
              { id: 'water_leak', label: 'Simulate Water Leak' },
              { id: 'refill_water', label: 'Refill Tank' },
              { id: 'normal', label: 'Reset Normal' },
            ].map((btn) => (
              <button
                key={btn.id}
                disabled={!isSim}
                onClick={() => onInjectScenario(btn.id)}
                className="rounded-lg border border-slate-700 bg-slate-800/80 px-3 py-1.5 text-xs font-medium text-slate-200 transition hover:border-cyan-500/50 hover:bg-slate-800 disabled:cursor-not-allowed disabled:opacity-40"
              >
                {btn.label}
              </button>
            ))}
          </div>
        </div>

        {/* Active Alerts */}
        <div className="rounded-xl border border-slate-800 bg-slate-900/70 p-5">
          <div className="flex items-center justify-between">
            <div className="flex items-center gap-2">
              <AlertTriangle className="h-4 w-4 text-rose-400" />
              <h3 className="text-sm font-semibold text-white">
                Active Maintenance Alerts ({alerts.length})
              </h3>
            </div>
            <button
              onClick={() => onNavigate('alerts')}
              className="text-xs font-medium text-cyan-400 hover:underline"
            >
              View All
            </button>
          </div>
          <div className="mt-3 space-y-2">
            {alerts.length === 0 ? (
              <div className="rounded-lg border border-emerald-500/20 bg-emerald-500/5 p-3 text-xs text-emerald-300">
                No active maintenance alerts. All subsystems operating normally.
              </div>
            ) : (
              alerts.slice(0, 4).map((al) => (
                <div
                  key={al.id}
                  className="flex items-start justify-between gap-3 rounded-lg border border-rose-500/25 bg-rose-500/5 p-3 text-xs"
                >
                  <div>
                    <span className="font-semibold uppercase text-rose-300">
                      {al.alert_type.replace('_', ' ')}
                    </span>
                    <p className="mt-0.5 text-slate-300">{al.message}</p>
                  </div>
                  <span className="shrink-0 rounded bg-rose-500/20 px-2 py-0.5 text-[10px] font-bold uppercase text-rose-300">
                    {al.severity}
                  </span>
                </div>
              ))
            )}
          </div>
        </div>
      </div>
    </div>
  )
}

