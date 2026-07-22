import { render, screen, fireEvent } from '@testing-library/react';
import { describe, it, expect, vi } from 'vitest';
import Modal from './Modal';

describe('Modal', () => {
  it('renders nothing when closed', () => {
    render(<Modal open={false} title="X" onClose={() => {}}>Body</Modal>);
    expect(screen.queryByText('Body')).not.toBeInTheDocument();
  });

  it('renders title, children, footer when open and closes on backdrop click', () => {
    const onClose = vi.fn();
    render(
      <Modal open title="Chi tiết" onClose={onClose} footer={<button>Đóng</button>}>
        Nội dung modal
      </Modal>
    );
    expect(screen.getByText('Chi tiết')).toBeInTheDocument();
    expect(screen.getByText('Nội dung modal')).toBeInTheDocument();
    fireEvent.click(screen.getByText('Nội dung modal').closest('div').parentElement);
    expect(onClose).toHaveBeenCalled();
  });
});
