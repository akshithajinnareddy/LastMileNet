import { memo, useEffect, useMemo, useState } from 'react'
import { divIcon } from 'leaflet'
import { CircleMarker, MapContainer, Marker, Polyline, Popup, TileLayer, Tooltip, useMap } from 'react-leaflet'
import 'leaflet/dist/leaflet.css'
import { stations } from './simulation'

const stationIcon = divIcon({
  className: 'station-marker', html: '<span></span>',
  iconSize: [26, 26], iconAnchor: [13, 13],
})

const clusterColors = ['#583da0', '#943e24', '#245d98', '#873665']

function FitMap({ bounds }) {
  const map = useMap()
  useEffect(() => {
    const fit = () => map.fitBounds(bounds, { padding: [35, 35], maxZoom: 15, animate: false })
    fit()
    const observer = new ResizeObserver(() => {
      map.invalidateSize({ pan: false, animate: false })
      fit()
    })
    observer.observe(map.getContainer())
    return () => observer.disconnect()
  }, [map, bounds])
  return null
}

function RouteMap({ result }) {
  const [tileState, setTileState] = useState('loading')
  const [routeFilter, setRouteFilter] = useState({ result: null, vehicleId: '' })
  const { scenario, request, data } = result
  const station = stations[scenario.station]
  const routes = useMemo(() => data.routes.filter(route => route.coordinates.length).map(route => ({
    ...route, positions: route.coordinates.map(point => [point.latitude, point.longitude]),
  })), [data.routes])
  const clusters = useMemo(() => request.demand_points.map((point, index) => {
    const color = clusterColors[index % clusterColors.length]
    const name = station.destinations.find(destination => destination[0] === point.stop_id)?.[1] ?? point.stop_id
    return {
      ...point, name, color,
      icon: divIcon({
        className: 'cluster-marker',
        html: `<span style="background-color:${color}">${point.expected_passengers}</span>`,
        iconSize: [29, 29], iconAnchor: [14, 14],
      }),
    }
  }), [request.demand_points, station])
  const bounds = useMemo(() => [
    station.position, ...clusters.map(point => [point.latitude, point.longitude]),
    ...routes.flatMap(route => route.positions),
  ], [station, clusters, routes])
  const vehicleId = routeFilter.result === result ? routeFilter.vehicleId : ''
  const visibleRoutes = routes.filter(route => (!vehicleId || `route:${route.vehicle_id}` === vehicleId))

  useEffect(() => {
    if (tileState !== 'loading') return
    const timer = setTimeout(() => setTileState('unavailable'), 6500)
    return () => clearTimeout(timer)
  }, [tileState])

  return (
    <section className="panel map-panel" aria-labelledby="map-heading">
      <div className="panel-heading">
        <div><h2 id="map-heading">Route map</h2><p>{station.name} Metro and surrounding destinations</p></div>
        <span className="tag">{scenario.mode === 'mock' ? 'Illustrative routes' : 'Backend routes'}</span>
      </div>
      <label className="route-filter">
        <span>Shuttle routes</span>
        <select value={vehicleId} disabled={!routes.length}
          onChange={event => setRouteFilter({ result, vehicleId: event.target.value })}>
          <option value="">{routes.length ? 'All routes' : 'No mappable routes'}</option>
          <option value="hidden">Hide routes</option>
          {routes.map(route => <option key={route.vehicle_id} value={`route:${route.vehicle_id}`}>{route.vehicle_id}</option>)}
        </select>
      </label>
      <div className="map-frame">
        <MapContainer center={station.position} zoom={14} scrollWheelZoom={false} aria-label="Metro feeder route map">
          <FitMap bounds={bounds} />
          <TileLayer
            attribution='&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a> contributors'
            url="https://tile.openstreetmap.org/{z}/{x}/{y}.png"
            eventHandlers={{
              tileerror: () => setTileState('unavailable'),
              tileloadstart: () => setTileState(state => state === 'unavailable' ? state : 'loading'),
              load: event => {
                const tiles = [...event.target.getContainer().querySelectorAll('img')]
                setTileState(tiles.length && tiles.every(tile => tile.naturalWidth > 0) ? 'ready' : 'unavailable')
              },
            }}
          />
          {visibleRoutes.filter(route => route.positions.length > 1).map(route => (
            <Polyline key={route.vehicle_id} positions={route.positions}
              pathOptions={{ color: '#08796c', weight: 4, opacity: 0.86, dashArray: scenario.mode === 'mock' ? '7 6' : undefined }}>
              <Popup>{route.vehicle_id} · {route.passenger_count} assigned</Popup>
              <Tooltip sticky>{route.vehicle_id}</Tooltip>
            </Polyline>
          ))}
          {visibleRoutes.filter(route => route.positions.length === 1).map(route => (
            <CircleMarker key={route.vehicle_id} center={route.positions[0]} radius={12}
              pathOptions={{ color: '#08796c', weight: 3, fill: false }}>
              <Popup>{route.vehicle_id} · {route.passenger_count} assigned</Popup>
              <Tooltip>{route.vehicle_id}</Tooltip>
            </CircleMarker>
          ))}
          {clusters.map(point => (
            <Marker key={point.stop_id} position={[point.latitude, point.longitude]}
              icon={point.icon} title={`${point.name} · ${point.expected_passengers} sample passengers`}
              eventHandlers={{ add: event => event.target.getElement()?.setAttribute('aria-label', `${point.name}, ${point.expected_passengers} sample passengers`) }}>
              <Popup>
                <strong>{point.name}</strong>
                <br />{point.expected_passengers} sample passengers
              </Popup>
            </Marker>
          ))}
          <Marker position={station.position} icon={stationIcon} title={`${station.name} Metro`} alt={`${station.name} Metro`}>
            <Popup>{station.name} Metro</Popup>
          </Marker>
        </MapContainer>
        {tileState === 'unavailable' && <span className="map-notice" role="status">Map tiles unavailable · schematic view</span>}
      </div>
      <ul className="legend" aria-label="Map legend">
        <li><i className="legend-station" />Metro station</li>
        <li>Numbers show sample passengers</li>
        <li><i className={`legend-route${scenario.mode === 'mock' ? ' illustrative' : ''}`} />Shuttle route</li>
        {clusters.map(point => (
          <li key={point.stop_id}><i className="legend-destination" style={{ backgroundColor: point.color }} />{point.name}</li>
        ))}
      </ul>
    </section>
  )
}

export default memo(RouteMap)
