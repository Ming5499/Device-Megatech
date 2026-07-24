import { MapContainer, TileLayer, Marker, Circle } from 'react-leaflet';
import L from 'leaflet';
import 'leaflet/dist/leaflet.css';

const CHECKIN_COLOR = '#2E7D32';
const OFFICE_COLOR = '#1E88E5';

function pinIcon(color) {
  return L.divIcon({
    html: `<svg width="24" height="24" viewBox="0 0 24 24"><circle cx="12" cy="12" r="8" fill="${color}" stroke="#fff" stroke-width="2"/></svg>`,
    className: '',
    iconSize: [24, 24],
    iconAnchor: [12, 12],
  });
}

const CHECKIN_ICON = pinIcon(CHECKIN_COLOR);
const OFFICE_ICON = pinIcon(OFFICE_COLOR);

function AttendanceLocationMap({ location }) {
  const { check_in_lat, check_in_lng, office } = location;
  return (
    <div>
      <div className="w-full h-[220px] rounded-lg overflow-hidden border border-line">
        <MapContainer center={[check_in_lat, check_in_lng]} zoom={16} style={{ height: '100%', width: '100%' }} scrollWheelZoom={false}>
          <TileLayer attribution="&copy; OpenStreetMap" url="https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png" />
          <Marker position={[check_in_lat, check_in_lng]} icon={CHECKIN_ICON} />
          {office && (
            <>
              <Marker position={[office.latitude, office.longitude]} icon={OFFICE_ICON} />
              <Circle
                center={[office.latitude, office.longitude]}
                radius={office.radius_meters}
                pathOptions={{ color: OFFICE_COLOR, fillColor: OFFICE_COLOR, fillOpacity: 0.15 }}
              />
            </>
          )}
        </MapContainer>
      </div>
      <div className="flex items-center gap-3 mt-2 text-[11.5px] text-ink-400">
        <span className="inline-flex items-center gap-1">
          <span className="w-2 h-2 rounded-full inline-block" style={{ background: CHECKIN_COLOR }} /> Vị trí chấm công
        </span>
        {office && (
          <span className="inline-flex items-center gap-1">
            <span className="w-2 h-2 rounded-full inline-block" style={{ background: OFFICE_COLOR }} /> Cơ sở
          </span>
        )}
      </div>
    </div>
  );
}

export default AttendanceLocationMap;
