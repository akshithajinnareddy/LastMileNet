export const stations = {
  'pattanagere-metro': {
    name: 'Pattanagere',
    position: [12.9197, 77.4992],
    destinations: [
      ['rv-college', 'RV College area', 12.9251, 77.4964, 28],
      ['bhel-layout', 'BHEL Layout', 12.9275, 77.5048, 23],
      ['global-village', 'Global Village area', 12.9139, 77.5018, 18],
      ['kengeri-satellite', 'Kengeri Satellite Town', 12.9231, 77.4885, 15],
    ],
  },
  'kengeri-metro': {
    name: 'Kengeri',
    position: [12.9084, 77.4764],
    destinations: [
      ['kengeri-town', 'Kengeri town centre', 12.9154, 77.4833, 24],
      ['kengeri-satellite', 'Kengeri Satellite Town', 12.9231, 77.4885, 21],
      ['kommaghatta', 'Kommaghatta area', 12.9211, 77.4667, 17],
      ['ramasandra', 'Ramasandra area', 12.9092, 77.4683, 12],
    ],
  },
}

export const initialScenario = {
  station: 'pattanagere-metro', time: '08:30', day: 'Monday', weather: 'Clear',
  event: 'None', fleet: '5', seats: '12', mode: 'mock',
}

const hourlyDemandProfile = [
  [0, 0.12], [5, 0.12], [6, 0.4], [7, 0.78], [8, 1], [9, 0.88],
  [10, 0.66], [12, 0.56], [14, 0.58], [16, 0.74], [17, 0.92],
  [18, 1.05], [19, 0.98], [20, 0.76], [21, 0.52], [22, 0.3], [24, 0.12],
]

function timeDemandFactor(time) {
  const [hours, minutes] = time.split(':').map(Number)
  const hour = hours + minutes / 60
  const upperIndex = hourlyDemandProfile.findIndex(([profileHour]) => profileHour >= hour)
  if (upperIndex <= 0) return hourlyDemandProfile[0][1]
  const [startHour, startFactor] = hourlyDemandProfile[upperIndex - 1]
  const [endHour, endFactor] = hourlyDemandProfile[upperIndex]
  const progress = (hour - startHour) / (endHour - startHour)
  return startFactor + (endFactor - startFactor) * progress
}

export function buildRequest(scenario) {
  const weekend = ['Saturday', 'Sunday'].includes(scenario.day)
  const weather = { Clear: 1, Cloudy: 1.03, Rain: 1.15 }[scenario.weather]
  const event = { None: 1, Moderate: 1.2, High: 1.45 }[scenario.event]
  const factor = timeDemandFactor(scenario.time) * (weekend ? 0.72 : 1) * weather * event

  return {
    corridor: 'Pattanagere-Kengeri',
    station: scenario.station,
    simulation_duration_minutes: 60,
    fleet_size: Number(scenario.fleet),
    vehicle_capacity: Number(scenario.seats),
    demand_points: stations[scenario.station].destinations.map(
      ([stop_id, , latitude, longitude, count]) => ({
        stop_id, latitude, longitude, expected_passengers: Math.round(count * factor),
      }),
    ),
  }
}

function mockDispatch(scenario, request, fixed) {
  const station = stations[scenario.station]
  const [latitude, longitude] = station.position
  const waiting = request.demand_points.map(point => ({ ...point, remaining: point.expected_passengers }))
  const total = waiting.reduce((sum, point) => sum + point.remaining, 0)
  const routes = []

  for (let index = 0; index < request.fleet_size; index++) {
    const points = fixed ? [waiting[index % waiting.length]] : waiting
    const route = { vehicle_id: `shuttle-${index + 1}`, stop_ids: [], coordinates: [{ latitude, longitude }], passenger_count: 0 }
    for (const point of points) {
      const assigned = Math.min(point.remaining, request.vehicle_capacity - route.passenger_count)
      if (!assigned) continue
      point.remaining -= assigned
      route.passenger_count += assigned
      route.stop_ids.push(point.stop_id)
      route.coordinates.push({ latitude: point.latitude, longitude: point.longitude })
    }
    if (fixed || route.passenger_count) routes.push(route)
  }

  const served = routes.reduce((sum, route) => sum + route.passenger_count, 0)
  return {
    summary: {
      total_demand: total,
      passengers_served: served,
      average_wait_minutes: served ? (fixed ? 12 : 6) + Math.round((total - served) / total * 50) / 10 : null,
      vehicles_used: routes.length,
    },
    routes,
  }
}

export function mockResult(scenario, request = buildRequest(scenario)) {
  return {
    scenario, request,
    data: mockDispatch(scenario, request, false),
    fixed: mockDispatch(scenario, request, true),
  }
}

export function occupancy(data, seats, fleetSize) {
  const capacity = fleetSize * seats
  return capacity ? Math.round(data.summary.passengers_served / capacity * 100) : null
}

export async function checkBackend(signal) {
  const response = await fetch('/backend/health', { signal: AbortSignal.any([signal, AbortSignal.timeout(3000)]) })
  return response.ok && (await response.json()).status === 'ok'
}

const nonnegative = value => Number.isFinite(value) && value >= 0

export async function runLive(request) {
  const response = await fetch('/backend/api/simulations', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(request),
    signal: AbortSignal.timeout(20000),
  }).catch(error => {
    throw new Error(error.name === 'TimeoutError' ? 'The simulation timed out. Try again.' : 'Could not reach the backend. Check that it is running.')
  })

  if (response.status === 422) {
    const body = await response.json().catch(() => null)
    const issues = Array.isArray(body?.detail) ? body.detail.map(issue =>
      `${(issue.loc ?? []).slice(1).join(' → ')}: ${issue.msg}`) : []
    throw new Error(issues.join(' · ') || 'The backend rejected the simulation inputs.')
  }
  if (response.status === 404 || response.status === 405) {
    throw new Error('The simulation endpoint is unavailable. Use Mock data to explore the dashboard.')
  }
  if (!response.ok) throw new Error(`The backend returned HTTP ${response.status}. Check the backend and try again.`)

  const data = await response.json().catch(() => null)
  const summary = data?.summary
  const validSummary = summary && [summary.total_demand, summary.passengers_served,
    summary.vehicles_used].every(nonnegative) &&
    (summary.average_wait_minutes === null || nonnegative(summary.average_wait_minutes))
  const validRoutes = Array.isArray(data?.routes) && data.routes.every(route =>
    typeof route?.vehicle_id === 'string' && nonnegative(route.passenger_count) &&
    Array.isArray(route.stop_ids) && Array.isArray(route.coordinates) &&
    route.coordinates.every(point => point && Number.isFinite(point.latitude) &&
      Math.abs(point.latitude) <= 90 && Number.isFinite(point.longitude) && Math.abs(point.longitude) <= 180))
  if (!validSummary || !validRoutes) throw new Error('The backend returned an invalid simulation response.')
  return data
}
