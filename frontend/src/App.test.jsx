import { render, screen } from '@testing-library/react';
import { describe, it, expect } from 'vitest';
import App from './App';

describe('App', () => {
  it('renders the FUWA brand mark', () => {
    render(<App />);
    expect(screen.getByText('FUWA AMS')).toBeInTheDocument();
  });
});
