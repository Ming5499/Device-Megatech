export interface CardProps { children: React.ReactNode; style?: React.CSSProperties; }
export interface KpiCardProps { label: string; value: string | number; sub?: string; color?: string; }
export interface Column { key: string; label: string; width?: string; }
export interface TableProps { columns: Column[]; rows: Record<string, React.ReactNode>[]; }
export interface DeviceStatusDotProps { online: boolean; label?: string; }
