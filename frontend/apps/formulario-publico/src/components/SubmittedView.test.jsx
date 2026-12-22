import { render, screen, waitFor } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { describe, it, expect, vi, beforeEach, afterEach } from 'vitest';
import SubmittedView from './SubmittedView';
import { api } from '../services/api';

vi.mock('../services/api', () => ({ api: { obtenerPdf: vi.fn() } }));

const mockSalir = vi.fn();
vi.mock('../context/DiligenciamientoContext', () => ({
  useDiligenciamiento: () => ({ salir: mockSalir }),
}));

describe('SubmittedView', () => {
  let assign;

  beforeEach(() => {
    vi.clearAllMocks();
    assign = vi.fn();
    vi.stubGlobal('location', { ...window.location, assign });
    URL.createObjectURL = vi.fn(() => 'blob:pdf');
    URL.revokeObjectURL = vi.fn();
  });

  afterEach(() => {
    vi.unstubAllGlobals();
  });

  it('pide el PDF por el id del formulario (no por el código) y abre el enlace temporal', async () => {
    api.obtenerPdf.mockResolvedValueOnce({ url: 'https://s3.example/f.pdf?firma', nombre: 'f.pdf' });
    render(<SubmittedView formularioId="f-1" codigoPeticion="SAG-1" />);

    await userEvent.click(screen.getByRole('button', { name: /Descargar formulario en PDF/i }));

    expect(api.obtenerPdf).toHaveBeenCalledWith('f-1');
    await waitFor(() => expect(assign).toHaveBeenCalledWith('https://s3.example/f.pdf?firma'));
    expect(screen.queryByRole('link', { name: /PDF/i })).toBeNull();  // ya no hay enlace con el código
  });

  it('en local descarga el archivo recibido', async () => {
    api.obtenerPdf.mockResolvedValueOnce({ archivo: new Blob(['%PDF']), nombre: 'SAG-1.pdf' });
    render(<SubmittedView formularioId="f-1" codigoPeticion="SAG-1" />);

    await userEvent.click(screen.getByRole('button', { name: /Descargar formulario en PDF/i }));

    await waitFor(() => expect(URL.createObjectURL).toHaveBeenCalled());
  });

  it('si la sesión terminó, lo explica', async () => {
    api.obtenerPdf.mockRejectedValueOnce({ status: 401 });
    render(<SubmittedView formularioId="f-1" codigoPeticion="SAG-1" />);

    await userEvent.click(screen.getByRole('button', { name: /Descargar formulario en PDF/i }));

    expect(await screen.findByRole('alert')).toHaveTextContent('Su sesión terminó');
  });

  it('Salir cierra la sesión', async () => {
    render(<SubmittedView formularioId="f-1" codigoPeticion="SAG-1" />);
    await userEvent.click(screen.getByRole('button', { name: 'Salir' }));
    expect(mockSalir).toHaveBeenCalled();
  });
});
