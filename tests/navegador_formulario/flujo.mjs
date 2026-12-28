// Recorre el formulario público en un navegador real contra el backend real (arnés de
// integración): cookies HttpOnly, revisión de Origin, subida de archivos, recarga, dos
// formularios, salir, enlace de un solo uso, renovación por actividad, aviso y PDF.
// Lo lanza tests/integration/test_formulario_en_navegadores.py con un JSON de datos.
import { chromium, firefox, webkit, devices } from '../../frontend/node_modules/playwright/index.mjs';
import { readFile, writeFile } from 'node:fs/promises';
import assert from 'node:assert/strict';

const datos = JSON.parse(await readFile(process.argv[2], 'utf8'));
const { url, navegador: nombre } = datos;
const NOMBRE_COOKIE = id => `sesion-formulario-${id}`;
const TITULO = /FORMULARIO DE VINCULACI/i;
const ESPERA = { timeout: 15000 };

// PLAYWRIGHT_SERVIDOR (ws://...) usa los navegadores de un servidor de Playwright, por
// ejemplo la imagen oficial en Docker, que trae WebKit con todas sus dependencias.
const servidor = process.env.PLAYWRIGHT_SERVIDOR;
const abrir = (tipo, opciones = {}) => (servidor && !opciones.channel ? tipo.connect(servidor) : tipo.launch(opciones));
const LANZADORES = {
  chromium: () => [abrir(chromium), {}],
  chrome: () => [abrir(chromium, { channel: 'chrome' }), {}],
  msedge: () => [abrir(chromium, { channel: 'msedge' }), {}],
  firefox: () => [abrir(firefox), {}],
  webkit: () => [abrir(webkit), {}],
  iphone: () => [abrir(webkit), { ...devices['iPhone 15'] }],
};
const [lanzamiento, opcionesDispositivo] = LANZADORES[nombre]();
const navegador = await lanzamiento;

// Todo lo que el navegador manda a /api: el Origin de cada petición que cambia algo y las respuestas.
const peticiones = [];
const registros = new Map();
const lecturas = [];
const errores = [];

async function nuevoContexto(opciones = {}) {
  const contexto = await navegador.newContext({ ...opcionesDispositivo, acceptDownloads: true, ...opciones });
  contexto.on('request', peticion => {
    if (!peticion.url().includes('/api/')) return;
    // Se registra en el acto (antes de que llegue la respuesta); las cabeceras se leen aparte.
    const registro = { metodo: peticion.method(), ruta: new URL(peticion.url()).pathname, origin: undefined, estado: undefined };
    registros.set(peticion, registro);
    peticiones.push(registro);
    lecturas.push(peticion.allHeaders().then(c => { registro.origin = c.origin ?? null; }));
  });
  contexto.on('requestfailed', peticion => {
    // Cortada por el propio navegador (recarga o cierre de la pestaña): no llegó al backend como rechazo.
    const registro = registros.get(peticion);
    if (registro) registro.estado = `cancelada: ${peticion.failure()?.errorText ?? ''}`;
  });
  contexto.on('response', respuesta => {
    const registro = registros.get(respuesta.request());
    if (registro) registro.estado = respuesta.status();
  });
  contexto.on('page', pagina => {
    pagina.on('pageerror', error => errores.push(error.message));
    pagina.on('dialog', dialogo => dialogo.accept());
  });
  return contexto;
}

async function ingresar(pagina, acceso) {
  await pagina.goto(url);
  await pagina.getByPlaceholder('Ej. SAG-3A7F2B1C').fill(acceso.codigo_peticion);
  await pagina.getByPlaceholder('PIN de 8 caracteres').fill(acceso.pin);
  await pagina.getByRole('button', { name: 'Ingresar' }).click();
  await pagina.getByText(TITULO).first().waitFor(ESPERA);
}

const pasos = [];
async function paso(nombrePaso, fn) {
  try {
    await fn();
    pasos.push({ paso: nombrePaso, ok: true });
  } catch (error) {
    pasos.push({ paso: nombrePaso, ok: false, error: error.message });
    for (const ctx of navegador.contexts()) {
      for (const [i, pag] of ctx.pages().entries()) {
        const texto = await pag.locator('body').innerText().catch(() => '');
        pasos.push({ pantalla: `${i}`, url: pag.url().replace(/#.*/, ''), texto: texto.slice(0, 600) });
      }
    }
    throw new Error(`[${nombre}] ${nombrePaso}: ${error.message}`);
  }
}

try {
  const { a, b, c, d } = datos.accesos;

  // 1. Código + PIN, cookie HttpOnly y subida de un documento desde la pantalla.
  const contexto = await nuevoContexto();
  const pagina = await contexto.newPage();
  await paso('ingreso con código y PIN', async () => {
    await ingresar(pagina, a);
  });
  await paso('la cookie es HttpOnly, SameSite=Strict y la página no la ve', async () => {
    const cookie = (await contexto.cookies()).find(k => k.name === NOMBRE_COOKIE(a.formulario_id));
    assert.ok(cookie, 'no llegó la cookie del formulario');
    assert.equal(cookie.httpOnly, true);
    assert.equal(cookie.sameSite, 'Strict');
    assert.equal(cookie.path, '/');
    const visibles = await pagina.evaluate(() => document.cookie);
    assert.ok(!visibles.includes('sesion-formulario'), 'la página puede leer la cookie');
  });
  await paso('subir un documento desde la pantalla (POST con archivo)', async () => {
    const selector = pagina.waitForEvent('filechooser');
    await pagina.locator('.file-upload-zone').first().click();
    await (await selector).setFiles({ name: 'rut.pdf', mimeType: 'application/pdf', buffer: Buffer.from('%PDF-1.4\nrut\n') });
    await pagina.locator('.file-name').first().waitFor(ESPERA);
  });

  // 2. Recargar no saca a la persona.
  await paso('recargar la página sigue dentro del formulario', async () => {
    await pagina.reload();
    await pagina.getByText(TITULO).first().waitFor(ESPERA);
    assert.equal(await pagina.getByText('Acceso Seguro').count(), 0);
    await pagina.locator('.file-name').first().waitFor(ESPERA);  // y el documento sigue ahí
  });

  // 3. Dos formularios en el mismo navegador.
  const pagina2 = await contexto.newPage();
  await paso('un segundo formulario en otra pestaña no saca al primero', async () => {
    await ingresar(pagina2, b);
    const nombres = (await contexto.cookies()).map(k => k.name);
    assert.ok(nombres.includes(NOMBRE_COOKIE(a.formulario_id)) && nombres.includes(NOMBRE_COOKIE(b.formulario_id)));
    await pagina.reload();
    await pagina.getByText(TITULO).first().waitFor(ESPERA);
    assert.equal(await pagina.evaluate(() => sessionStorage.getItem('sagrilaft_formulario_en_pestana')), a.formulario_id);
    assert.equal(await pagina2.evaluate(() => sessionStorage.getItem('sagrilaft_formulario_en_pestana')), b.formulario_id);
  });

  // 4. Salir en una pestaña no cierra la otra.
  await paso('salir cierra solo ese formulario', async () => {
    await pagina2.getByRole('button', { name: 'Salir' }).click();
    await pagina2.getByText('Cerró su sesión. Para continuar, ingrese con su código de petición y PIN.').waitFor(ESPERA);
    const nombres = (await contexto.cookies()).map(k => k.name);
    assert.ok(!nombres.includes(NOMBRE_COOKIE(b.formulario_id)), 'la cookie del formulario cerrado sigue');
    await pagina2.reload();
    await pagina2.getByText('Acceso Seguro').waitFor(ESPERA);
    await pagina.reload();
    await pagina.getByText(TITULO).first().waitFor(ESPERA);
  });
  await contexto.close();

  // 5. Enlace del correo con reloj controlado: renovación por actividad y aviso.
  const contextoEnlace = await nuevoContexto();
  await contextoEnlace.clock.install();
  const paginaEnlace = await contextoEnlace.newPage();
  await paso('el enlace del correo entra y se borra de la barra de direcciones', async () => {
    await paginaEnlace.goto(`${url}/#t=${c.token_diligenciamiento}`);
    await paginaEnlace.getByText(TITULO).first().waitFor(ESPERA);
    assert.ok(!paginaEnlace.url().includes(c.token_diligenciamiento), `el token sigue en ${paginaEnlace.url()}`);
  });
  await paso('con actividad la llave se renueva (pasados 5 minutos)', async () => {
    await paginaEnlace.clock.fastForward('05:01');
    const renovacion = paginaEnlace.waitForResponse(r => r.url().includes('/sesion/renovar'), ESPERA);
    await paginaEnlace.mouse.click(5, 5);
    assert.equal((await renovacion).status(), 200);
  });
  await paso('sin actividad aparece el aviso 5 minutos antes y "Seguir trabajando" renueva', async () => {
    await paginaEnlace.clock.fastForward('56:00');
    const aviso = paginaEnlace.getByText(/Su sesión se cerrará en \d+ minutos? por inactividad/);
    await aviso.waitFor(ESPERA);
    const renovacion = paginaEnlace.waitForResponse(r => r.url().includes('/sesion/renovar'), ESPERA);
    await paginaEnlace.getByRole('button', { name: 'Seguir trabajando' }).click();
    assert.equal((await renovacion).status(), 200);
    await aviso.waitFor({ state: 'hidden', ...ESPERA });
  });
  await contextoEnlace.close();

  await paso('el mismo enlace por segunda vez pide código y PIN', async () => {
    const otro = await nuevoContexto();
    const p = await otro.newPage();
    await p.goto(`${url}/#t=${c.token_diligenciamiento}`);
    await p.getByText('Este enlace ya se usó o no es válido. Ingrese con el código de petición y el PIN que recibió en el mismo correo.').waitFor(ESPERA);
    assert.ok(!p.url().includes(c.token_diligenciamiento));
    await otro.close();
  });

  // 6. Enviar desde la página, recargar y descargar el PDF con la sesión.
  await paso('enviar, recargar y descargar el PDF', async () => {
    const ctx = await nuevoContexto();
    const p = await ctx.newPage();
    await ingresar(p, d);
    const estado = await p.evaluate(async id => (await fetch(`/api/formularios/${id}/enviar`, {
      method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ alertas_ignoradas: [] }),
    })).status, d.formulario_id);
    assert.equal(estado, 200, 'el envío desde la página fue rechazado');
    await p.reload();
    await p.getByText('¡Formulario Enviado!').waitFor(ESPERA);
    const descarga = p.waitForEvent('download', ESPERA);
    await p.getByRole('button', { name: /Descargar formulario en PDF/i }).click();
    assert.ok((await descarga).suggestedFilename().endsWith('.pdf'));
    await ctx.close();
  });

  // 7. El navegador mandó Origin en TODA petición que cambia algo, y ninguna dio 403.
  await paso('Origin presente en cada POST/PUT/DELETE y ningún 403', async () => {
    await Promise.all(lecturas);
    const sinEstado = peticiones.filter(p => p.estado === undefined).map(p => `${p.metodo} ${p.ruta}`);
    assert.deepEqual(sinEstado, [], `peticiones sin respuesta registrada: ${sinEstado.join(', ')}`);
    const cambios = peticiones.filter(p => !['GET', 'HEAD', 'OPTIONS'].includes(p.metodo));
    assert.ok(cambios.some(p => p.ruta.endsWith('/documentos') && p.metodo === 'POST'), 'no hubo subida');
    const sinOrigin = cambios.filter(p => p.origin !== url).map(p => `${p.metodo} ${p.ruta} origin=${p.origin}`);
    assert.deepEqual(sinOrigin, []);
    const rechazadas = peticiones.filter(p => p.estado === 403).map(p => `${p.metodo} ${p.ruta}`);
    assert.deepEqual(rechazadas, []);
  });

  assert.deepEqual(errores, [], `errores de JavaScript: ${errores.join(' | ')}`);
} finally {
  const resumen = {
    navegador: nombre,
    version: navegador.version(),
    pasos,
    peticiones_que_cambian: peticiones
      .filter(p => !['GET', 'HEAD', 'OPTIONS'].includes(p.metodo))
      .map(({ metodo, ruta, origin, estado }) => ({ metodo, ruta: ruta.replace(/[0-9a-f-]{36}/g, '{id}'), origin, estado })),
  };
  await writeFile(datos.resultado, JSON.stringify(resumen, null, 2));
  await navegador.close();
}
