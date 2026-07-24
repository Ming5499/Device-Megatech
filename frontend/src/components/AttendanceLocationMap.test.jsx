import { render, screen } from '@testing-library/react';
import { describe, it, expect, vi } from 'vitest';
import AttendanceLocationMap from './AttendanceLocationMap';

vi.mock('react-leaflet', () => ({
  MapContainer: ({ children, center }) => <div data-testid="map-container" data-center={JSON.stringify(center)}>{children}</div>,
  TileLayer: () => <div data-testid="tile-layer" />,
  Marker: ({ position }) => <div data-testid="marker" data-position={JSON.stringify(position)} />,
  Circle: ({ center, radius }) => <div data-testid="circle" data-center={JSON.stringify(center)} data-radius={radius} />,
}));
vi.mock('leaflet', () => ({
  default: { divIcon: vi.fn(() => ({})) },
}));

describe('AttendanceLocationMap', () => {
  it('renders the map centered on the check-in point with a check-in marker', () => {
    render(<AttendanceLocationMap location={{ check_in_lat: 16.05, check_in_lng: 108.2, office: null }} />);
    expect(screen.getByTestId('map-container')).toHaveAttribute('data-center', JSON.stringify([16.05, 108.2]));
    expect(screen.getAllByTestId('marker')).toHaveLength(1);
    expect(screen.queryByTestId('circle')).not.toBeInTheDocument();
  });

  it('adds an office marker and geofence circle when office is present', () => {
    render(<AttendanceLocationMap location={{
      check_in_lat: 16.05, check_in_lng: 108.2,
      office: { name: 'Trụ sở chính', latitude: 16.0678, longitude: 108.2208, radius_meters: 200 },
    }} />);
    expect(screen.getAllByTestId('marker')).toHaveLength(2);
    const circle = screen.getByTestId('circle');
    expect(circle).toHaveAttribute('data-center', JSON.stringify([16.0678, 108.2208]));
    expect(circle).toHaveAttribute('data-radius', '200');
  });
});
