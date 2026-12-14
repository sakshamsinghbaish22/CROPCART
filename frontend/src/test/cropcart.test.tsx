import { describe, it, expect } from 'vitest';
import { render, screen } from '@testing-library/react';
import { MemoryRouter } from 'react-router-dom';
import { formatINR, formatISTDateTime, formatQty } from '../lib/format';
import { CropCartLogo } from '../components/ui/CropCartLogo';
import { GradeBadge, StatusBadge } from '../components/ui/Primitives';

describe('CropCart Formatting & UI Components', () => {
  it('formats Indian Rupees accurately', () => {
    expect(formatINR(1250)).toContain('1,250.00');
    expect(formatINR(40.5)).toContain('₹');
  });

  it('formats quantities cleanly with units', () => {
    expect(formatQty(5, 'kg')).toBe('5 kg');
    expect(formatQty(2.5, 'quintal')).toBe('2.5 quintal');
  });

  it('formats UTC timestamps in Asia/Kolkata IST', () => {
    const out = formatISTDateTime('2026-12-14T10:00:00Z');
    expect(out).toContain('IST');
  });

  it('renders CropCartLogo wordmark cleanly', () => {
    render(
      <MemoryRouter>
        <CropCartLogo variant="wordmark" />
      </MemoryRouter>
    );
    expect(screen.getByText(/Fresh from Farms/i)).toBeInTheDocument();
  });

  it('renders GradeBadge and StatusBadge appropriately', () => {
    render(
      <div>
        <GradeBadge grade="A" />
        <StatusBadge status="pending_acceptance" />
      </div>
    );
    expect(screen.getByText('Grade A')).toBeInTheDocument();
    expect(screen.getByText('Pending Acceptance')).toBeInTheDocument();
  });
});
