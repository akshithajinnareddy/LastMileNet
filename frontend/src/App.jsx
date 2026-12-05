import { useEffect, useState } from 'react'
import RouteMap from './RouteMap'
import { buildRequest, checkBackend, initialScenario, mockResult, occupancy, runLive, stations } from './simulation'

const paths = {
  transit: 'M4 18v-7a3 3 0 0 1 3-3h10a3 3 0 0 1 3 3v7M4 14h16M7 18v2m10-2v2M8 5h8m-8 12h.01m8 0h.01',
  location: 'M20 10c0 5-8 10-8 10s-8-5-8-10a8 8 0 1 1 16 0Z M15 10a3 3 0 1 0-6 0 3 3 0 0 0 6 0Z',
  controls: 'M4 7h16M4 12h16M4 17h16M8 5v4m8 1v4m-6 1v4',
  demand: 'M16 20v-2a4 4 0 0 0-4-4H6a4 4 0 0 0-4 4v2m20 0v-2a4 4 0 0 0-3-4M13 7a4 4 0 1 1-8 0 4 4 0 0 1 8 0Zm4-4a4 4 0 0 1 0 8',
  seats: 'M6 4v9a2 2 0 0 0 2 2h11m-9-3h8a3 3 0 0 1 3 3v2H8a4 4 0 0 1-4-4V4h2Zm2 13v3m11-3v3',
  waiting: 'M7 3h10M7 21h10M8 3v4c0 3 8 7 8 10v4m0-18v4c0 3-8 7-8 10v4',
  clock: 'M22 12a10 10 0 1 1-20 0 10 10 0 0 1 20 0Zm-10-5v5l3 2',
  occupancy: 'M3 20h18M6 16v-4m6 4V8m6 8V4',
  play: 'm8 5 12 7-12 7V5Z',
  info: 'M22 12a10 10 0 1 1-20 0 10 10 0 0 1 20 0Zm-10-1v5m0-8h.01',
  warning: 'M12 3 2 21h20L12 3Zm0 6v5m0 3h.01',
  arrow: 'M4 12h15m-6-6 6 6-6 6',
}

const presets = [
  { label: 'Normal Demand', time: '11:00', day: 'Wednesday', weather: 'Clear', event: 'None', fleet: '6', seats: '12' },
  { label: 'Peak Hour', time: '08:30', day: 'Monday', weather: 'Clear', event: 'None', fleet: '6', seats: '12' },
  { label: 'Demand Surge', time: '18:30', day: 'Friday', weather: 'Rain', event: 'High', fleet: '6', seats: '12' },
]

const stages = [
  ['Demand Prediction', 'Estimate passenger volume for each destination.', 'Random Forest', 'Scenario-based sample counts'],
  ['Passenger Clustering', 'Group nearby destinations into shuttle stops.', 'DBSCAN', 'Predefined destination groups'],
  ['Shuttle Optimization', 'Assign passengers and plan routes within seat limits.', 'OR-Tools with greedy fallback', 'Simple seat allocation'],
  ['Dispatch Simulation', 'Compare wait times, occupancy and coverage.', 'Fixed and dynamic dispatch', 'Illustrative dispatch metrics'],
]

function Icon({ name, size = 18 }) {
  return <svg width={size} height={size} viewBox="0 0 24 24" fill="none" stroke="currentColor"
    strokeWidth="1.7" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true"><path d={paths[name]} /></svg>
}

const format = new Intl.NumberFormat('en-IN', { maximumFractionDigits: 1 })
const display = (value, unit = '') => value == null ? '—' : `${format.format(value)}${unit}`

function Field({ label, name, options, scenario, update, value, ...attributes }) {
  return (
    <label className="field">
      <span>{label}</span>
      {options ? (
        <select name={name} value={value ?? scenario[name]} onChange={update}>
          {options.map(option => {
            const [value, label] = Array.isArray(option) ? option : [option, option]
            return <option key={value} value={value}>{label}</option>
          })}
        </select>
      ) : <input name={name} value={scenario[name]} onChange={update} required {...attributes} />}
    </label>
  )
}

function Results({ result }) {
  const { data, request, scenario } = result
  const { summary } = data
  const firstTripCapacity = request.fleet_size * request.vehicle_capacity
  const firstTripShortfall = Math.max(0, summary.total_demand - firstTripCapacity)
  const metrics = [
    ['Predicted demand', summary.total_demand, '', 'Passengers in the scenario', 'demand', 'Total passenger demand reported for the run. Mock mode uses sample counts derived from the scenario.'],
    ['Available capacity', firstTripCapacity, '', 'Seats on the first trip', 'seats', 'Available shuttles multiplied by seats per shuttle, assuming one trip per vehicle.'],
    ['Allocated shuttles', summary.vehicles_used, '', `Of ${request.fleet_size} available`, 'transit', 'Number of vehicles used during the simulation.'],
    ['Unserved passengers', Math.max(0, summary.total_demand - summary.passengers_served), '', 'At the end of the simulation', 'waiting', 'Total demand minus passengers served over the full simulation period.'],
    ['Average wait time', summary.average_wait_minutes, ' min', 'Estimated from dispatch demand', 'clock', 'Estimated average wait. Sample demand points do not include individual passenger arrival times.'],
    ['Fleet seat utilization', occupancy(data, request.vehicle_capacity, request.fleet_size), '%', 'Of all seats available in the fleet', 'occupancy', 'Passengers assigned to routes divided by all seats available across the selected fleet, including unused shuttles. This is a planning ratio, not a measure of prediction accuracy.'],
  ]

  return (
    <section aria-labelledby="results-heading">
      <div className="results-heading">
        <div>
          <h2 id="results-heading">Simulation results</h2>
          <p>{stations[scenario.station].name} Metro · {scenario.day}, {scenario.time} IST · 60 min</p>
        </div>
        <span className={`tag ${scenario.mode === 'mock' ? 'sample-tag' : 'live-tag'}`}>
          {scenario.mode === 'mock' ? 'Mock results' : 'Backend results · sample demand'}
        </span>
      </div>
      <div className="metric-grid">
        {metrics.map(([label, value, unit, caption, icon, definition]) => (
          <article className={`metric metric-${icon}`} key={label}>
            <div className="metric-label"><Icon name={icon} />{label}
              <details className="metric-help" onKeyDown={event => {
                if (event.key === 'Escape') event.currentTarget.open = false
              }}>
                <summary aria-label={`About ${label.toLowerCase()}`}><Icon name="info" size={15} /></summary>
                <span className="metric-definition">{definition}</span>
              </details>
            </div>
            <strong>{display(value, unit)}</strong>
            <p>{caption}</p>
          </article>
        ))}
      </div>
      {firstTripShortfall > 0 && <div className="capacity-warning" role="status">
        <Icon name="warning" />
        <p><strong>First-trip capacity shortfall</strong> · {display(firstTripShortfall)} passengers exceed the seats available on the initial trip. The unserved KPI counts passengers still unserved at the end of the run.</p>
      </div>}
    </section>
  )
}

function PassengerOutlook({ result }) {
  const { data, request, scenario } = result
  const { summary } = data
  const unserved = Math.max(0, summary.total_demand - summary.passengers_served)

  return (
    <section className="panel passenger-outlook" aria-labelledby="passenger-outlook-heading">
      <div className="panel-heading">
        <div>
          <h2 id="passenger-outlook-heading">Passenger outlook</h2>
          <p>What this plan may mean for riders</p>
        </div>
      </div>
      <div className="passenger-outlook-body">
        <p>
          At {scenario.time} from {stations[scenario.station].name} Metro, the plan assigns seats to{' '}
          <strong>{display(summary.passengers_served)} of {display(summary.total_demand)} expected riders</strong>.
          {unserved > 0
            ? ` About ${display(unserved)} riders may not get a seat on the planned departures.`
            : ' The plan has a seat for every expected rider.'}
        </p>
        <p>
          Estimated average wait: <strong>{display(summary.average_wait_minutes, ' min')}</strong>.
          {' '}This is a planning estimate; seats are not booked for individual passengers.
        </p>
        <p className="passenger-capacity-note">
          {request.fleet_size} shuttles · {request.vehicle_capacity} seats per shuttle
        </p>
      </div>
    </section>
  )
}

function RiderDashboard({ result, destinationId }) {
  const { data, scenario } = result
  const { summary } = data
  const unserved = Math.max(0, summary.total_demand - summary.passengers_served)
  const highDemand = unserved > 0
  const destination = stations[scenario.station].destinations.find(([id]) => id === destinationId)
  const destinationPoint = result.request.demand_points.find(point => point.stop_id === destinationId)
  const routePlanned = data.routes.some(route => route.stop_ids.includes(destinationId))
  const riderStatus = !routePlanned ? 'No route shown' : highDemand ? 'Busy period' : 'Route planned'

  return (
    <section className="panel rider-summary" aria-labelledby="rider-summary-heading">
      <div className="rider-summary-heading">
        <div>
          <span className="eyebrow">METRO FEEDER OUTLOOK</span>
          <h2 id="rider-summary-heading">Your ride to {destination?.[1]}</h2>
          <p>{stations[scenario.station].name} Metro · {scenario.day} · {scenario.time}</p>
        </div>
        <span className={`rider-status ${highDemand || !routePlanned ? 'rider-status-busy' : 'rider-status-ok'}`}>
          {riderStatus}
        </span>
      </div>
      <div className="rider-stat-grid">
        <div><span>Expected riders to area</span><strong>{display(destinationPoint?.expected_passengers)}</strong></div>
        <div><span>Riders served overall</span><strong>{display(summary.passengers_served)}</strong></div>
        <div><span>Estimated wait</span><strong>{display(summary.average_wait_minutes, ' min')}</strong></div>
      </div>
      <p className="rider-message">
        {highDemand
          ? `Demand is higher than planned fleet capacity. Around ${display(unserved)} riders across the corridor may need to wait for another shuttle.`
          : 'The current plan has seats for all expected riders across the corridor.'}
        {' '}This is a scenario estimate, not a live seat reservation.
      </p>
    </section>
  )
}

function Pipeline({ result }) {
  const mock = result.scenario.mode === 'mock'
  const status = typeof result.data.status === 'string' && result.data.status.trim()

  return (
    <section className="panel pipeline" aria-labelledby="pipeline-heading">
      <div className="panel-heading">
        <div><h2 id="pipeline-heading">AI processing pipeline</h2>
          <p>{mock ? 'This run uses frontend mock outputs. Planned algorithms were not run.' : 'The backend returned simulation results. The API does not report which algorithms ran.'}</p>
        </div>
        <span className="tag">{mock ? 'Mock run' : `Backend run · ${status || 'status unavailable'}`}</span>
      </div>
      <ol className="pipeline-stages">
        {stages.map(([name, description, planned, sample], index) => (
          <li key={name}>
            {index < stages.length - 1 && <Icon name="arrow" size={15} />}
            <h3>{name}</h3>
            <p>{description}</p>
            <dl>
              <div><dt>Planned</dt><dd>{planned}</dd></div>
              <div><dt>{mock ? 'Mock output' : 'Algorithm status'}</dt><dd>{mock ? sample : 'Not reported'}</dd></div>
            </dl>
          </li>
        ))}
      </ol>
    </section>
  )
}

function Comparison({ result }) {
  const { fixed, data, request } = result
  const getValues = dispatch => [
    dispatch.summary.average_wait_minutes,
    occupancy(dispatch, request.vehicle_capacity, request.fleet_size),
    dispatch.summary.passengers_served,
    Math.max(0, dispatch.summary.total_demand - dispatch.summary.passengers_served),
  ]
  const fixedValues = fixed ? getValues(fixed) : []
  const dynamicValues = getValues(data)

  return (
    <section className="panel comparison" aria-labelledby="comparison-heading">
      <div className="panel-heading">
        <div>
          <h2 id="comparison-heading">Dispatch comparison</h2>
          <p>{fixed ? 'Illustrative fixed vs. dynamic dispatch' : 'Fixed baseline unavailable from the API'}</p>
        </div>
      </div>
      <table>
        <thead><tr><th scope="col">Metric</th><th scope="col">Fixed</th><th scope="col">{fixed ? 'Dynamic' : 'Backend'}</th></tr></thead>
        <tbody>
          {['Average wait', 'Fleet seat utilization', 'Passengers served', 'Passengers unserved'].map((label, index) => {
            const unit = [' min', '%', '', ''][index]
            return <tr key={label}><th scope="row">{label}</th><td>{display(fixedValues[index], unit)}</td>
              <td className="dynamic-value">{display(dynamicValues[index], unit)}</td></tr>
          })}
        </tbody>
      </table>
    </section>
  )
}

function Allocation({ result }) {
  const seats = result.request.vehicle_capacity
  const routes = result.data.routes
  return (
    <section className="panel" aria-labelledby="allocation-heading">
      <div className="panel-heading">
        <div><h2 id="allocation-heading">Shuttle allocation</h2><p>Assigned passengers and seating capacity</p></div>
        <span className="tag">{routes.length} listed</span>
      </div>
      {routes.length ? (
        <div className="allocation-list" tabIndex={0} role="region" aria-label="Shuttle allocations">
          {routes.map(route => {
            const percent = Math.round(route.passenger_count / seats * 100)
            return (
              <div key={route.vehicle_id} className="shuttle">
                <div className="shuttle-label"><Icon name="transit" /><strong>{route.vehicle_id}</strong></div>
                <span>{route.passenger_count} / {seats} seats</span>
                <div className="shuttle-meter">
                  <progress max={seats} value={route.passenger_count} aria-label={`${route.vehicle_id} occupied seats`} />
                  <span>{percent}%</span>
                </div>
              </div>
            )
          })}
        </div>
      ) : <p className="empty">The simulation returned no shuttle routes.</p>}
    </section>
  )
}

export default function App() {
  const [scenario, setScenario] = useState(initialScenario)
  const [audience, setAudience] = useState('rider')
  const [destinationId, setDestinationId] = useState(stations[initialScenario.station].destinations[0][0])
  const [result, setResult] = useState(() => mockResult(initialScenario))
  const [backend, setBackend] = useState('Checking backend')
  const [pending, setPending] = useState(false)
  const [error, setError] = useState('')
  const field = { scenario, update: event => {
    const { name, value } = event.target
    setScenario(current => ({ ...current, [name]: value }))
    if (name === 'station') setDestinationId(stations[value].destinations[0][0])
    setError('')
  } }

  useEffect(() => {
    const controller = new AbortController()
    const refresh = async () => {
      const connected = await checkBackend(controller.signal).catch(() => false)
      if (!controller.signal.aborted) setBackend(connected ? 'Backend reachable' : 'Backend unavailable')
    }
    refresh()
    const timer = setInterval(refresh, 15000)
    return () => {
      controller.abort()
      clearInterval(timer)
    }
  }, [])

  async function handleRun(event) {
    event.preventDefault()
    setError('')
    if (scenario.mode === 'mock') {
      setResult(mockResult(scenario))
      return
    }

    const request = buildRequest(scenario)
    setPending(true)
    try {
      setResult({ scenario, request, data: await runLive(request) })
    } catch (error) {
      setError(`${error.message} Previous results are still displayed.`)
    } finally {
      setPending(false)
    }
  }

  return (
    <>
      <header className="app-header">
        <div className="header-inner">
          <div className="brand"><div className="brand-icon"><Icon name="transit" size={25} /></div>
            <div><strong>LastMileNet</strong><small>Metro feeder operations</small></div>
          </div>
          <div className="header-details">
            <span className="city"><Icon name="location" size={16} /> Bengaluru, India</span>
            <span className="connection" role="status"><i className={backend === 'Backend reachable' ? 'connected' : undefined} />{backend}</span>
          </div>
        </div>
      </header>
      <main>
        <div className="page-heading">
          <div>
            <h1>{audience === 'rider' ? 'Your feeder ride' : 'Simulation dashboard'}</h1>
            <p>{audience === 'rider' ? 'Check the service outlook for your station and travel time.' : 'Plan metro feeder capacity and compare shuttle dispatch performance.'}</p>
          </div>
          <div className="page-heading-actions">
            <div className="audience-switch" role="group" aria-label="Dashboard view">
              <button type="button" aria-pressed={audience === 'rider'} onClick={() => setAudience('rider')}>Rider view</button>
              <button type="button" aria-pressed={audience === 'operator'} onClick={() => setAudience('operator')}>Operator view</button>
            </div>
            <span className="corridor"><Icon name="location" size={16} /> Pattanagere–Kengeri corridor</span>
          </div>
        </div>
        <div className={`workspace ${audience === 'rider' ? 'rider-workspace' : ''}`}>
          <aside className="controls panel" aria-labelledby="controls-heading">
            <div className="controls-header"><Icon name="controls" /><h2 id="controls-heading">{audience === 'rider' ? 'Trip details' : 'Simulation controls'}</h2></div>
            <form onSubmit={handleRun}>
              <fieldset disabled={pending}>
                <legend className="sr-only">Simulation inputs</legend>
                {audience === 'rider' ? (
                  <>
                    <Field {...field} label="Metro station" name="station" options={Object.entries(stations).map(([id, station]) => [id, station.name])} />
                    <Field {...field} label="Destination area" name="destination" value={destinationId}
                      options={stations[scenario.station].destinations.map(([id, name]) => [id, name])}
                      update={event => setDestinationId(event.target.value)} />
                    <Field {...field} label="Travel time (IST)" name="time" type="time" />
                    <Field {...field} label="Day" name="day" options={['Monday', 'Tuesday', 'Wednesday', 'Thursday', 'Friday', 'Saturday', 'Sunday']} />
                    <button className="run-button" type="submit"><Icon name="play" size={16} />{pending ? 'Checking service…' : 'Check ride outlook'}</button>
                  </>
                ) : (
                  <>
                <div className="preset-group" role="group" aria-labelledby="presets-heading">
                  <h3 id="presets-heading">Quick scenarios</h3>
                  <div className="preset-buttons">
                    {presets.map(({ label, ...values }) => (
                      <button type="button" key={label}
                        aria-pressed={Object.entries(values).every(([key, value]) => scenario[key] === value)}
                        onClick={() => {
                          setScenario(current => ({ ...current, ...values }))
                          setError('')
                        }}>{label}</button>
                    ))}
                  </div>
                </div>
                <Field {...field} label="Metro station" name="station" options={Object.entries(stations).map(([id, station]) => [id, station.name])} />
                <div className="field-pair">
                  <Field {...field} label="Time (IST)" name="time" type="time" />
                  <Field {...field} label="Day of week" name="day" options={['Monday', 'Tuesday', 'Wednesday', 'Thursday', 'Friday', 'Saturday', 'Sunday']} />
                </div>
                <div className="field-pair">
                  <Field {...field} label="Weather" name="weather" options={['Clear', 'Cloudy', 'Rain']} />
                  <Field {...field} label="Event level" name="event" options={['None', 'Moderate', 'High']} />
                </div>
                <div className="field-pair">
                  <Field {...field} label="Available shuttles" name="fleet" type="number" min="1" max="100" step="1" />
                  <Field {...field} label="Seats per shuttle" name="seats" type="number" min="1" max="100" step="1" />
                </div>
                <div className="mode-field">
                  <Field {...field} label="Simulation source" name="mode" options={ [['mock', 'Mock data'], ['live', 'Backend API']] } />
                  <p>{scenario.mode === 'mock' ? 'Illustrative demand changes with time, day, weather and events.' : 'Sends time-adjusted sample demand points to the backend.'}</p>
                </div>
                <button className="run-button" type="submit"><Icon name="play" size={16} />{pending ? 'Running simulation…' : 'Run Simulation'}</button>
                  </>
                )}
              </fieldset>
              {error && <p className="error" role="alert">{error}</p>}
            </form>
          </aside>
          <div className="results" aria-busy={pending}>
            {audience === 'rider' ? (
              <>
                <RiderDashboard result={result} destinationId={destinationId} />
                <RouteMap result={result} />
              </>
            ) : (
              <>
                <Results result={result} />
                <PassengerOutlook result={result} />
                <RouteMap result={result} />
                <Pipeline result={result} />
                <div className="detail-grid"><Comparison result={result} /><Allocation result={result} /></div>
              </>
            )}
          </div>
        </div>
        <div className="sr-only" role="status">{pending ? 'Running simulation' : `Showing ${result.scenario.mode === 'mock' ? 'mock' : 'backend'} results for ${stations[result.scenario.station].name}, ${result.scenario.day} at ${result.scenario.time}. ${result.data.summary.passengers_served} passengers served.`}</div>
      </main>
    </>
  )
}
