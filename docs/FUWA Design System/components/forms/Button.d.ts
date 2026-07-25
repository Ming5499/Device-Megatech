import React from 'react';
export interface ButtonProps {
  variant?: 'primary' | 'secondary' | 'warning' | 'danger' | 'ghost';
  size?: 'md' | 'lg';
  disabled?: boolean;
  icon?: React.ReactNode;
  children: React.ReactNode;
  onClick?: () => void;
}
