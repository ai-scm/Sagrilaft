import { StrictMode } from 'react';
import { renderHook, act } from '@testing-library/react';
import { describe, it, expect, vi, beforeEach, afterEach } from 'vitest';
import { DiligenciamientoProvider, useDiligenciamiento, MENSAJES_SESION } from './DiligenciamientoContext';
import { api, configurarManejadorAuthError } from '../services/api';
import * as storage from '../utils/borradorStorage';

vi.mock('../services/api', () => ({
  api: {
    ingresarConCodigo: vi.fn(),
    ingresarConEnlace: vi.fn(),
    recuperarSesion: vi.fn(),
    renovarSesion: vi.fn(),
    cerrarSesion: vi.fn(),
  },
  configurarManejadorAuthError: vi.fn(),
}));

vi.mock('../utils/borradorStorage', () => ({
  leerBorradorDeStorage: vi.fn(() => null),
  eliminarBorradorDeStorage: vi.fn(),
  borradorEsFormularioEnviado: vi.fn(() => false),
}));

const CLAVE_PESTANA = 'sagrilaft_formulario_en_pestana';
const UNA_HORA = 60 * 60 * 1000;

/** Respuesta del backend al abrir una sesión (formulario + vencimiento local). */
const sesion = (id = 'f-1', extra = {}) => ({
  formulario: { id, codigo_peticion: 'SAG-1', estado: 'borrador', ...extra },
  venceMs: Date.now() + UNA_HORA,
});

const montar = (wrapper = DiligenciamientoProvider) => renderHook(() => useDiligenciamiento(), { wrapper });

const esperarCarga = (result) => vi.waitFor(() => expect(result.current.cargando).toBe(false));

/** El manejador de 401 que el contexto registró en el cliente HTTP. */
const manejador401 = () => configurarManejadorAuthError.mock.calls.filter(([h]) => h).at(-1)[0];

describe('DiligenciamientoContext', () => {
  beforeEach(() => {
    vi.clearAllMocks();
    storage.leerBorradorDeStorage.mockReturnValue(null);
    storage.borradorEsFormularioEnviado.mockReturnValue(false);
    sessionStorage.clear();
    window.history.replaceState(null, '', '/');
  });

  afterEach(() => {
    vi.useRealTimers();
  });

  describe('Enlace del correo', () => {
    it('quita el token de la barra de direcciones antes de usarlo y entra', async () => {
      window.history.replaceState(null, '', '/#t=TOKEN-DEL-CORREO');
      let urlAlUsarlo;
      api.ingresarConEnlace.mockImplementation(async () => {
        urlAlUsarlo = window.location.href;
        return sesion('f-1');
      });

      const { result } = montar();
      await esperarCarga(result);

      expect(api.ingresarConEnlace).toHaveBeenCalledWith('TOKEN-DEL-CORREO');
      expect(urlAlUsarlo).not.toContain('TOKEN-DEL-CORREO');
      expect(window.location.href).not.toContain('TOKEN-DEL-CORREO');
      expect(result.current.sesionActiva).toBe(true);
      expect(result.current.formularioId).toBe('f-1');
      expect(sessionStorage.getItem(CLAVE_PESTANA)).toBe('f-1');  // la pestaña recuerda su formulario
    });

    it('no acepta el formato viejo ?token=: el token no debe ir donde llega al servidor', async () => {
      window.history.replaceState(null, '', '/?token=TOKEN-VIEJO');

      const { result } = montar();
      await esperarCarga(result);

      expect(api.ingresarConEnlace).not.toHaveBeenCalled();
      expect(result.current.sesionActiva).toBe(false);
    });

    it('si el enlace ya se usó, pide entrar con código y PIN', async () => {
      window.history.replaceState(null, '', '/#t=USADO');
      api.ingresarConEnlace.mockRejectedValueOnce({ status: 404, code: 'ENLACE_USADO_O_INVALIDO' });

      const { result } = montar();
      await esperarCarga(result);

      expect(result.current.sesionActiva).toBe(false);
      expect(result.current.error).toBe(
        'Este enlace ya se usó o no es válido. Ingrese con el código de petición y el PIN que recibió en el mismo correo.',
      );
    });

    it('si el acceso venció, lo dice', async () => {
      window.history.replaceState(null, '', '/#t=VENCIDO');
      api.ingresarConEnlace.mockRejectedValueOnce({ status: 410, code: 'ACCESO_EXPIRADO' });

      const { result } = montar();
      await esperarCarga(result);

      expect(result.current.error).toBe(MENSAJES_SESION.ACCESO_EXPIRADO);
    });

    it('en desarrollo (StrictMode) usa el enlace una sola vez', async () => {
      window.history.replaceState(null, '', '/#t=UNA-VEZ');
      api.ingresarConEnlace.mockResolvedValue(sesion());
      const ConStrictMode = ({ children }) => (
        <StrictMode><DiligenciamientoProvider>{children}</DiligenciamientoProvider></StrictMode>
      );

      const { result } = montar(ConStrictMode);
      await esperarCarga(result);

      expect(api.ingresarConEnlace).toHaveBeenCalledTimes(1);
      expect(result.current.sesionActiva).toBe(true);
    });
  });

  describe('Recargar la página', () => {
    it('recupera el formulario de la pestaña sin pedir el PIN', async () => {
      sessionStorage.setItem(CLAVE_PESTANA, 'f-7');
      api.recuperarSesion.mockResolvedValueOnce(sesion('f-7'));

      const { result } = montar();
      await esperarCarga(result);

      expect(api.recuperarSesion).toHaveBeenCalledWith('f-7');
      expect(result.current.sesionActiva).toBe(true);
    });

    it('usa el borrador local de ese mismo formulario (cambios aún sin guardar en el servidor)', async () => {
      sessionStorage.setItem(CLAVE_PESTANA, 'f-7');
      storage.leerBorradorDeStorage.mockReturnValue({ formularioId: 'f-7', formData: { razon_social: 'Local' } });
      api.recuperarSesion.mockResolvedValueOnce(sesion('f-7'));

      const { result } = montar();
      await esperarCarga(result);

      expect(result.current.snapshotInicial._borradorLocalPrecedente.formData.razon_social).toBe('Local');
    });

    it('si la llave ya venció, vuelve al ingreso y olvida el formulario', async () => {
      sessionStorage.setItem(CLAVE_PESTANA, 'f-7');
      api.recuperarSesion.mockRejectedValueOnce({ status: 401 });

      const { result } = montar();
      await esperarCarga(result);

      expect(result.current.sesionActiva).toBe(false);
      expect(result.current.error).toBe(MENSAJES_SESION.SESION_TERMINADA);
      expect(sessionStorage.getItem(CLAVE_PESTANA)).toBeNull();
    });

    it('sin red, avisa el error de conexión', async () => {
      sessionStorage.setItem(CLAVE_PESTANA, 'f-7');
      api.recuperarSesion.mockRejectedValueOnce(new TypeError('Failed to fetch'));

      const { result } = montar();
      await esperarCarga(result);

      expect(result.current.error).toBe(MENSAJES_SESION.ERROR_CONEXION);
    });
  });

  describe('Borrador local al abrir sin sesión', () => {
    it('elimina el borrador de un formulario ya enviado', async () => {
      storage.leerBorradorDeStorage.mockReturnValue({ codigoPeticion: 'XYZ' });
      storage.borradorEsFormularioEnviado.mockReturnValue(true);

      const { result } = montar();

      expect(storage.eliminarBorradorDeStorage).toHaveBeenCalled();
      expect(result.current.borradorLocal).toBeNull();
    });

    it('ya no entra sin ingresar: un borrador sin código de petición se descarta', async () => {
      storage.leerBorradorDeStorage.mockReturnValue({ formData: { razon_social: 'Sin acceso' } });

      const { result } = montar();

      expect(result.current.sesionActiva).toBe(false);
      expect(storage.eliminarBorradorDeStorage).toHaveBeenCalled();
    });

    it('con código de petición, lo ofrece para retomar después de ingresar', async () => {
      storage.leerBorradorDeStorage.mockReturnValue({ formularioId: 'f-1', codigoPeticion: 'XYZ' });

      const { result } = montar();

      expect(result.current.sesionActiva).toBe(false);
      expect(result.current.borradorLocal.codigoPeticion).toBe('XYZ');
    });
  });

  describe('Ingreso con código y PIN', () => {
    it('entra y conserva el borrador local solo si es del mismo formulario', async () => {
      storage.leerBorradorDeStorage.mockReturnValue({ formularioId: 'otro', codigoPeticion: 'XYZ' });
      api.ingresarConCodigo.mockResolvedValueOnce(sesion('f-1'));
      const { result } = montar();

      await act(async () => { await result.current.ingresarConCredenciales('SAG-1', 'PIN'); });

      expect(result.current.sesionActiva).toBe(true);
      expect(result.current.snapshotInicial._borradorLocalPrecedente).toBeNull();
      expect(storage.eliminarBorradorDeStorage).toHaveBeenCalled();
    });

    it.each([
      ['CREDENCIALES_INVALIDAS', 'Código de petición o PIN incorrecto. Verifique los datos.'],
      ['FORMULARIO_YA_ENVIADO', 'Este formulario ya fue enviado y no puede recuperarse.'],
      ['OTRO', 'Error al conectar con el servidor. Intente nuevamente.'],
    ])('muestra un mensaje claro para %s', async (code, mensaje) => {
      api.ingresarConCodigo.mockRejectedValueOnce({ code });
      const { result } = montar();

      await act(async () => { await result.current.ingresarConCredenciales('SAG-1', 'MAL'); });

      expect(result.current.error).toBe(mensaje);
      expect(result.current.sesionActiva).toBe(false);
    });
  });

  describe('Cierre de la sesión', () => {
    const entrar = async () => {
      api.ingresarConCodigo.mockResolvedValueOnce(sesion('f-1'));
      const hook = montar();
      await act(async () => { await hook.result.current.ingresarConCredenciales('SAG-1', 'PIN'); });
      return hook;
    };

    it('un 401 con la sesión abierta vuelve al ingreso', async () => {
      const { result } = await entrar();

      act(() => manejador401()());

      expect(result.current.sesionActiva).toBe(false);
      expect(result.current.error).toBe(MENSAJES_SESION.SESION_TERMINADA);
      expect(sessionStorage.getItem(CLAVE_PESTANA)).toBeNull();
    });

    it('un 401 sin sesión (PIN incorrecto) no pisa el mensaje del ingreso', async () => {
      const { result } = montar();
      act(() => manejador401()());
      expect(result.current.error).toBeNull();
    });

    it('Salir borra la cookie en el backend y lo informa', async () => {
      const { result } = await entrar();
      api.cerrarSesion.mockResolvedValueOnce(null);

      await act(async () => { await result.current.salir(); });

      expect(api.cerrarSesion).toHaveBeenCalledWith('f-1');
      expect(result.current.sesionActiva).toBe(false);
      expect(result.current.aviso).toBe(MENSAJES_SESION.SESION_CERRADA);
      expect(result.current.error).toBeNull();
      expect(sessionStorage.getItem(CLAVE_PESTANA)).toBeNull();
    });

    it('Salir sin red cierra igual (la cookie vence sola)', async () => {
      const { result } = await entrar();
      api.cerrarSesion.mockRejectedValueOnce(new TypeError('Failed to fetch'));

      await act(async () => { await result.current.salir(); });

      expect(result.current.sesionActiva).toBe(false);
    });

    it('al vencer la llave sin actividad, cierra por inactividad', async () => {
      vi.useFakeTimers({ shouldAdvanceTime: true });
      api.ingresarConCodigo.mockResolvedValueOnce({ ...sesion('f-1'), venceMs: Date.now() + 2000 });
      const { result } = montar();
      await act(async () => { await result.current.ingresarConCredenciales('SAG-1', 'PIN'); });

      await act(async () => { vi.advanceTimersByTime(2500); });

      expect(result.current.sesionActiva).toBe(false);
      expect(result.current.error).toBe(MENSAJES_SESION.SESION_VENCIDA_POR_INACTIVIDAD);
    });
  });
});
