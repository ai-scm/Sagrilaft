import { describe, it, expect, vi, beforeEach, afterEach } from 'vitest';
import { api } from './api';

const MINUTO = 60 * 1000;

function respuesta(cuerpo, { status = 200, headers = {} } = {}) {
  const esJson = typeof cuerpo === 'object' && !(cuerpo instanceof Blob);
  return new Response(esJson ? JSON.stringify(cuerpo) : cuerpo, {
    status,
    headers: esJson ? { 'content-type': 'application/json', ...headers } : headers,
  });
}

describe('api del formulario público', () => {
  let fetchMock;

  beforeEach(() => {
    fetchMock = vi.fn();
    vi.stubGlobal('fetch', fetchMock);
  });

  afterEach(() => {
    vi.unstubAllGlobals();
  });

  it('el enlace del correo se usa con POST y el token en el cuerpo, nunca en la URL', async () => {
    fetchMock.mockResolvedValueOnce(respuesta({ id: 'f-1', sesion: { vence: new Date(Date.now() + 60 * MINUTO).toISOString() } }));

    await api.ingresarConEnlace('TOKEN-SECRETO');

    const [url, opciones] = fetchMock.mock.calls[0];
    expect(url).toBe('/api/accesos-manuales/enlace/ingresar');
    expect(url).not.toContain('TOKEN-SECRETO');
    expect(opciones.method).toBe('POST');
    expect(JSON.parse(opciones.body)).toEqual({ token: 'TOKEN-SECRETO' });
    expect(opciones.credentials).toBe('same-origin');
  });

  it('separa el formulario de la sesión y mide el vencimiento con la hora del servidor', async () => {
    const servidor = Date.now() - 10 * MINUTO;  // el reloj del computador va 10 minutos adelantado
    fetchMock.mockResolvedValueOnce(respuesta(
      { id: 'f-1', razon_social: 'ACME', sesion: { vence: new Date(servidor + 60 * MINUTO).toISOString() } },
      { headers: { date: new Date(servidor).toUTCString() } },
    ));

    const { formulario, venceMs } = await api.ingresarConCodigo('SAG-1', 'PIN');

    expect(formulario).toEqual({ id: 'f-1', razon_social: 'ACME' });
    expect(Math.round((venceMs - Date.now()) / MINUTO)).toBe(60);
  });

  it('nunca manda una cabecera Authorization: la llave va sola en la cookie', async () => {
    fetchMock.mockResolvedValueOnce(respuesta({ vence: new Date(Date.now() + 60 * MINUTO).toISOString() }));
    await api.renovarSesion('f-1');
    const [url, opciones] = fetchMock.mock.calls[0];
    expect(url).toBe('/api/formularios/f-1/sesion/renovar');
    expect(opciones.headers?.Authorization).toBeUndefined();
  });

  it.each([
    [404, 'ENLACE_USADO_O_INVALIDO'],
    [410, 'ACCESO_EXPIRADO'],
  ])('el enlace con respuesta %s queda como %s', async (status, code) => {
    fetchMock.mockResolvedValueOnce(respuesta({ detail: 'x' }, { status }));
    await expect(api.ingresarConEnlace('T')).rejects.toMatchObject({ code });
  });

  it('enviar ya no manda el PIN ni credenciales', async () => {
    fetchMock.mockResolvedValueOnce(respuesta({ valido: true, errores: [] }));
    await api.enviarFormulario('f-1', []);
    expect(JSON.parse(fetchMock.mock.calls[0][1].body)).toEqual({ alertas_ignoradas: [] });
  });

  it('el PDF con S3 llega como enlace temporal en JSON', async () => {
    fetchMock.mockResolvedValueOnce(respuesta({ url: 'https://s3.example/f.pdf?firma', nombre_archivo: 'f.pdf' }));
    expect(await api.obtenerPdf('f-1')).toEqual({ url: 'https://s3.example/f.pdf?firma', nombre: 'f.pdf' });
    expect(fetchMock.mock.calls[0][0]).toBe('/api/formularios/f-1/pdf');
  });

  it('el PDF en local llega como archivo, con su nombre', async () => {
    fetchMock.mockResolvedValueOnce(respuesta('%PDF-1.4', {
      headers: { 'content-type': 'application/pdf', 'content-disposition': 'attachment; filename="SAG-1.pdf"' },
    }));
    const pdf = await api.obtenerPdf('f-1');
    expect(pdf.nombre).toBe('SAG-1.pdf');
    expect(await pdf.archivo.text()).toBe('%PDF-1.4');
  });

  it('el PDF sin sesión responde el estado para avisar', async () => {
    fetchMock.mockResolvedValueOnce(respuesta({ detail: 'no' }, { status: 401 }));
    await expect(api.obtenerPdf('f-1')).rejects.toMatchObject({ status: 401 });
  });
});
