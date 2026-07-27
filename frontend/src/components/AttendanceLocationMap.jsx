import { MapContainer, TileLayer, Marker } from 'react-leaflet';
import L from 'leaflet';
import 'leaflet/dist/leaflet.css';

const CHECKIN_COLOR = '#2E7D32';
const CHECKOUT_COLOR = '#1E88E5';

function pinIcon(color) {
  return L.divIcon({
    html: `<svg width="24" height="24" viewBox="0 0 24 24"><circle cx="12" cy="12" r="8" fill="${color}" stroke="#fff" stroke-width="2"/></svg>`,
    className: '',
    iconSize: [24, 24],
    iconAnchor: [12, 12],
  });
}

const CHECKIN_ICON = pinIcon(CHECKIN_COLOR);
const CHECKOUT_ICON = pinIcon(CHECKOUT_COLOR);

// NOTE: matched_location (from the backend's find_nearest_location) only carries a name/type,
// not coordinates -- it is the nearest candidate out of every active office + approved
// checkin_location, and re-exposing its coordinates here would require changing
// find_nearest_location's shared return shape (also consumed by remote_checkin's response,
// which is documented/tested as exactly {name, type}). So this map deliberately does not draw
// a reference marker/geofence circle for it -- it shows the employee's actual check-in/check-out
// pins (the real data this map's job is to show) plus a text label with the matched location's
// name and distance/radius.
function AttendanceLocationMap({ location }) {
  const {
    check_in_lat,
    check_in_lng,
    check_out_lat,
    check_out_lng,
    matched_location,
    distance_meters,
    gps_radius_meters,
  } = location;
  const hasCheckout = check_out_lat != null && check_out_lng != null;

  return (
    <div>
      <div className="w-full h-[220px] rounded-lg overflow-hidden border border-line">
        <MapContainer center={[check_in_lat, check_in_lng]} zoom={16} style={{ height: '100%', width: '100%' }} scrollWheelZoom={false}>
          <TileLayer attribution="&copy; OpenStreetMap" url="https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png" />
          <Marker position={[check_in_lat, check_in_lng]} icon={CHECKIN_ICON} />
          {hasCheckout && <Marker position={[check_out_lat, check_out_lng]} icon={CHECKOUT_ICON} />}
        </MapContainer>
      </div>
      <div className="flex items-center gap-3 mt-2 text-[11.5px] text-ink-400 flex-wrap">
        <span className="inline-flex items-center gap-1">
          <span className="w-2 h-2 rounded-full inline-block" style={{ background: CHECKIN_COLOR }} /> Vị trí chấm công vào
        </span>
        {hasCheckout && (
          <span className="inline-flex items-center gap-1">
            <span className="w-2 h-2 rounded-full inline-block" style={{ background: CHECKOUT_COLOR }} /> Vị trí chấm công ra
          </span>
        )}
      </div>
      {(matched_location || distance_meters != null) && (
        <div className="text-[11.5px] text-ink-400 mt-1">
          {matched_location && (
            <>
              Địa điểm gần nhất: <span className="font-semibold">{matched_location.name}</span>
              {distance_meters != null && ' · '}
            </>
          )}
          {distance_meters != null && <>Cách {distance_meters}m{gps_radius_meters != null && ` (bán kính cho phép ${gps_radius_meters}m)`}</>}
        </div>
      )}
    </div>
  );
}

export default AttendanceLocationMap;
