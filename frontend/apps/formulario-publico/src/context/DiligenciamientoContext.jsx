/**
 * Sesión de la contraparte en el formulario público.
 *
 * Formas de entrar:
 *   1. Enlace del correo (`/#t=<token>`): se quita de la barra de direcciones antes de
 *      usarlo y se cambia por la sesión con POST. Sirve una sola vez.
 *   2. Recarga de la página: si la pestaña recuerda su formulario, se recupera con la
 *      cookie vigente, sin pedir el PIN.
 *   3. Código de petición + PIN.
 *
 * La llave viaja en una cookie HttpOnly por formulario que esta página no ve: aquí solo
 * se guarda la hora de vencimiento para avisar y cerrar a tiempo (useVigenciaSesion).
 * Cualquier 401 del backend cierra la sesión y vuelve a la pantalla de ingreso.
 */
import { createContext, useCallback, useContext, useEffect, useRef, useState } from 'react';
import { api, configurarManejadorAuthError } from '../services/api';
import {
  leerBorradorDeStorage,
  eliminarBorradorDeStorage,
  borradorEsFormularioEnviado,
} from '../utils/borradorStorage';
import { formularioRecordado, olvidarFormulario, recordarFormulario } from '../utils/sesionPestana';
import { useVigenciaSesion } from '../hooks/sesion/useVigenciaSesion';

export const MENSAJES_SESION = {
  ENLACE_USADO_O_INVALIDO:
    'Este enlace ya se usó o no es válido. Ingrese con el código de petición y el PIN que recibió en el mismo correo.',
  ACCESO_EXPIRADO: 'El acceso ha expirado. Solicite un nuevo enlace al área responsable.',
  CREDENCIALES_INVALIDAS: 'Código de petición o PIN incorrecto. Verifique los datos.',
  FORMULARIO_YA_ENVIADO: 'Este formulario ya fue enviado y no puede recuperarse.',
  SESION_TERMINADA: 'Su sesión terminó. Ingrese de nuevo con su código de petición y PIN; lo que guardó no se pierde.',
  SESION_VENCIDA_POR_INACTIVIDAD:
    'Su sesión se cerró por inactividad. Ingrese de nuevo con su código de petición y PIN; lo que guardó no se pierde.',
  SESION_CERRADA: 'Cerró su sesión. Para continuar, ingrese con su código de petición y PIN.',
  ERROR_CONEXION: 'Error al conectar con el servidor. Intente nuevamente.',
};

const DiligenciamientoContext = createContext();

/**
 * Lee el token del enlace (`/#t=<token>`) y lo quita de la barra de direcciones (y del
 * historial). Va después de "#", así que el navegador nunca lo manda al servidor.
 */
function _tomarTokenDelEnlace() {
  const token = new URLSearchParams(window.location.hash.replace(/^#/, '')).get('t');
  if (token) {
    window.history.replaceState(null, '', window.location.pathname);
  }
  return token;
}

function _mensajeDeError(err) {
  return MENSAJES_SESION[err?.code] ?? MENSAJES_SESION.ERROR_CONEXION;
}

export function DiligenciamientoProvider({ children }) {
  const [sesionActiva, setSesionActiva] = useState(false);
  const [snapshotInicial, setSnapshotInicial] = useState(null);
  const [borradorLocal, setBorradorLocal] = useState(null);
  const [cargando, setCargando] = useState(true);
  const [error, setError] = useState(null);
  const [aviso, setAviso] = useState(null);
  const [formularioId, setFormularioId] = useState(null);
  const [venceMs, setVenceMs] = useState(null);
  const sesionActivaRef = useRef(false);

  const _terminar = useCallback(({ error: mensajeError = null, aviso: mensajeAviso = null } = {}) => {
    sesionActivaRef.current = false;
    olvidarFormulario();
    setSesionActiva(false);
    setSnapshotInicial(null);
    setFormularioId(null);
    setVenceMs(null);
    setError(mensajeError);
    setAviso(mensajeAviso);
    // El borrador local que haya quedado sirve para retomar al volver a ingresar.
    setBorradorLocal(leerBorradorDeStorage());
  }, []);

  /** Entra al formulario con la respuesta del backend (ingreso, enlace o recarga). */
  const _entrar = useCallback(({ formulario, venceMs: vence }) => {
    // El borrador local de ESTE formulario puede tener cambios más recientes que el
    // servidor (una recarga antes del autoguardado remoto): useRecuperacionSesion los
    // mezcla. El de otro formulario no se usa.
    const borrador = leerBorradorDeStorage();
    formulario._borradorLocalPrecedente =
      borrador && String(borrador.formularioId) === String(formulario.id) ? borrador : null;
    eliminarBorradorDeStorage();

    recordarFormulario(formulario.id);
    sesionActivaRef.current = true;
    setFormularioId(formulario.id);
    setVenceMs(vence);
    setSnapshotInicial(formulario);
    setBorradorLocal(null);
    setError(null);
    setAviso(null);
    setSesionActiva(true);
  }, []);

  // Cualquier 401 con la sesión abierta (llave vencida, PIN regenerado...) la cierra.
  useEffect(() => {
    configurarManejadorAuthError(() => {
      if (sesionActivaRef.current) _terminar({ error: MENSAJES_SESION.SESION_TERMINADA });
    });
    return () => configurarManejadorAuthError(null);
  }, [_terminar]);

  // El arranque corre una sola vez: el enlace es de un solo uso, y en desarrollo React
  // (StrictMode) ejecuta los efectos dos veces. La referencia se conserva entre las dos.
  const arranqueHecho = useRef(false);
  useEffect(() => {
    if (arranqueHecho.current) return;
    arranqueHecho.current = true;

    const token = _tomarTokenDelEnlace();
    if (token) {
      api.ingresarConEnlace(token)
        .then(_entrar)
        .catch(err => setError(_mensajeDeError(err)))
        .finally(() => setCargando(false));
      return;
    }

    const recordado = formularioRecordado();
    if (recordado) {
      api.recuperarSesion(recordado)
        .then(_entrar)
        .catch(err => {
          if (err?.status === 401) {
            olvidarFormulario();
            setError(MENSAJES_SESION.SESION_TERMINADA);
          } else {
            setError(MENSAJES_SESION.ERROR_CONEXION);
          }
          setBorradorLocal(leerBorradorDeStorage());
        })
        .finally(() => setCargando(false));
      return;
    }

    const borrador = leerBorradorDeStorage();
    if (borrador) {
      if (borradorEsFormularioEnviado(borrador) || !borrador.codigoPeticion) {
        // Enviado, o de antes de que existiera el ingreso con código y PIN: no se puede
        // asociar a ningún acceso.
        eliminarBorradorDeStorage();
      } else {
        setBorradorLocal(borrador);
      }
    }
    setCargando(false);
  }, [_entrar]);

  const ingresarConCredenciales = async (codigoPeticion, pin) => {
    setCargando(true);
    setError(null);
    setAviso(null);
    try {
      _entrar(await api.ingresarConCodigo(codigoPeticion, pin));
    } catch (err) {
      setError(_mensajeDeError(err));
    } finally {
      setCargando(false);
    }
  };

  /** Cierre por el sistema (401, vencimiento): vuelve al ingreso con el mensaje dado. */
  const cerrarSesion = useCallback((mensajeError) => {
    _terminar({ error: mensajeError || MENSAJES_SESION.SESION_TERMINADA });
  }, [_terminar]);

  /** "Salir": la persona cierra su sesión. Borra la cookie en el backend. */
  const salir = useCallback(async () => {
    const id = formularioId;
    try {
      if (id) await api.cerrarSesion(id);
    } catch {
      // Si falla (sin red), la cookie vence sola con la llave.
    }
    _terminar({ aviso: MENSAJES_SESION.SESION_CERRADA });
  }, [formularioId, _terminar]);

  const alVencer = useCallback(() => {
    _terminar({ error: MENSAJES_SESION.SESION_VENCIDA_POR_INACTIVIDAD });
  }, [_terminar]);

  const vigencia = useVigenciaSesion({
    formularioId,
    venceMs,
    activa: sesionActiva,
    alRenovar: setVenceMs,
    alVencer,
  });

  const descartarBorrador = () => {
    eliminarBorradorDeStorage();
    setBorradorLocal(null);
    setError(null);
    setAviso(null);
  };

  return (
    <DiligenciamientoContext.Provider value={{
      sesionActiva,
      snapshotInicial,
      borradorLocal,
      cargando,
      error,
      aviso,
      formularioId,
      vigencia,
      ingresarConCredenciales,
      cerrarSesion,
      salir,
      descartarBorrador,
    }}>
      {children}
    </DiligenciamientoContext.Provider>
  );
}

export const useDiligenciamiento = () => useContext(DiligenciamientoContext);
