export interface BadgeProps { tone?: 'success' | 'warning' | 'danger' | 'neutral' | 'info'; children: React.ReactNode; }
export interface ProgressBarProps { value: number; tone?: 'success' | 'warning' | 'danger'; }
export interface ToastProps { message: string; visible: boolean; }
