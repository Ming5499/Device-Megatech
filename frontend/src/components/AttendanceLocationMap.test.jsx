import { render, screen } from '@testing-library/react';
import { describe, it, expect, vi } from 'vitest';
import AttendanceLocationMap from './AttendanceLocationMap';

vi.mock('react-leaflet', () => ({
  MapContainer: ({ children, center }) => <div data-testid="map-container" data-center={JSON.stringify(center)}>{children}</div>,
  TileLayer: () => <div data-testid="tile-layer" />,
  Marker: ({ position }) => <div data-testid="marker" data-position={JSON.stringify(position)} />,
}));
vi.mock('leaflet', () => ({
  default: { divIcon: vi.fn(() => ({})) },
}));

describe('AttendanceLocationMap', () => {
  it('renders the map centered on the check-in point with only a check-in marker when there is no check-out yet', () => {
    render(<AttendanceLocationMap location={{
      check_in_lat: 16.05, check_in_lng: 108.2, check_out_lat: null, check_out_lng: null,
      matched_location: null, distance_meters: null, gps_radius_meters: 100,
    }} />);
    expect(screen.getByTestId('map-container')).toHaveAttribute('data-center', JSON.stringify([16.05, 108.2]));
    expect(screen.getAllByTestId('marker')).toHaveLength(1);
    expect(screen.queryByText(/Vị trí chấm công ra/)).not.toBeInTheDocument();
  });

  it('adds a distinct check-out marker when check-out coordinates are present', () => {
    render(<AttendanceLocationMap location={{
      check_in_lat: 16.05, check_in_lng: 108.2, check_out_lat: 16.06, check_out_lng: 108.21,
      matched_location: null, distance_meters: null, gps_radius_meters: 100,
    }} />);
    const markers = screen.getAllByTestId('marker');
    expect(markers).toHaveLength(2);
    expect(markers[1]).toHaveAttribute('data-position', JSON.stringify([16.06, 108.21]));
    expect(screen.getByText(/Vị trí chấm công ra/)).toBeInTheDocument();
  });

  it('shows the matched location name and distance when the check-in was within radius', () => {
    render(<AttendanceLocationMap location={{
      check_in_lat: 16.0678, check_in_lng: 108.2208, check_out_lat: null, check_out_lng: null,
      matched_location: { name: 'Trụ sở chính', type: 'office' }, distance_meters: 12, gps_radius_meters: 100,
    }} />);
    expect(screen.getByText(/Trụ sở chính/)).toBeInTheDocument();
    expect(screen.getByText(/Cách 12m/)).toBeInTheDocument();
  });

  it('shows only the distance (no matched-location name) when the check-in was out of range', () => {
    render(<AttendanceLocationMap location={{
      check_in_lat: 16.09, check_in_lng: 108.25, check_out_lat: null, check_out_lng: null,
      matched_location: null, distance_meters: 2395, gps_radius_meters: 100,
    }} />);
    expect(screen.queryByText(/Địa điểm gần nhất/)).not.toBeInTheDocument();
    expect(screen.getByText(/Cách 2395m/)).toBeInTheDocument();
  });

  it('renders no distance/location line at all when neither is available', () => {
    render(<AttendanceLocationMap location={{
      check_in_lat: 16.05, check_in_lng: 108.2, check_out_lat: null, check_out_lng: null,
      matched_location: null, distance_meters: null, gps_radius_meters: 100,
    }} />);
    expect(screen.queryByText(/Cách/)).not.toBeInTheDocument();
    expect(screen.queryByText(/Địa điểm gần nhất/)).not.toBeInTheDocument();
  });
});
