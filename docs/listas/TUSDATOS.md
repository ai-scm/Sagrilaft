# Consultas de listas con Tusdatos

Esta guía explica cómo funciona la consulta de listas cuando el módulo trabaja con
Tusdatos (la modalidad «externa»). Está pensada para quien revisa los resultados o
atiende la operación. El detalle técnico está en la
[arquitectura, sección 11](ARQUITECTURA_LISTAS.md#11-cómo-se-añade-una-fuente-o-un-proveedor).

Revisada contra el código y AWS el 30-11-2026. Staging y producción usan esta modalidad
**contra el sandbox de Tusdatos** (resultados de ejemplo, sin créditos). Ninguno tiene todavía
credenciales del servicio real ([P15](../produccion/PENDIENTES_PRODUCCION.md#p15)). Qué se probó
y en qué ambiente: [pruebas de punta a punta](PRUEBAS_E2E_TUSDATOS.md).

## Qué se consulta

Tusdatos busca por **número de documento**. Se aceptan cuatro tipos:

| Documento | Qué hace falta |
|---|---|
| Cédula de ciudadanía (CC) | El número. La fecha de expedición es opcional: con ella Tusdatos valida que coincida y consulta fuentes adicionales |
| Cédula de extranjería (CE) | El número y la fecha de expedición |
| Pasaporte | El número y el nombre completo |
| NIT | Solo el número, sin puntos ni dígito de verificación, como lo pide Tusdatos. Si se escribe «900.123.456-7», el sistema envía «900123456» |

El número se envía siempre sin puntos, comas, guiones ni espacios. En el NIT también se quita el
dígito de verificación, siempre que vaya separado por guion: un dígito pegado («9001234567») no se
puede distinguir y se envía tal cual. Esa misma forma del número es la que se usa para reconocer el
mismo documento al reutilizar una consulta reciente, seguirla o reintentarla: «900000152»,
«900000152-1», «900.000.152» y «900.000.152-1» son el mismo NIT. Antes del 2026-12-01 el NIT escrito
con dígito y sin él se tomaba como dos documentos y la segunda consulta gastaba otro crédito. El
historial y el detalle muestran el número como se envió y, si se escribió distinto, cómo se escribió;
la constancia de auditoría conserva lo escrito.

Si falta algo, el portal rechaza la consulta antes de enviarla y no se gasta ningún
crédito. El nombre solo se pide y se envía con el pasaporte; en los demás casos Tusdatos
resuelve el nombre por su cuenta. País del documento y fecha de nacimiento no se piden:
Tusdatos no los usa (siguen en la búsqueda simulada).

Desde el 2026-11-27, en modo Tusdatos el portal tiene un solo botón, «Generar reporte»: el
equipo escribe a mano el tipo y el número de documento (y la fecha de expedición o el nombre
cuando aplican); no se precarga nada del expediente. Antes de consultar se muestra un resumen
de los datos para verificarlos y confirmar. Cada reporte consulta un solo documento; para la
contraparte y el representante legal se generan dos reportes. El historial muestra el
documento consultado. La búsqueda por archivos y la simulada conservan sus dos botones.

## Qué fuentes se revisan

Solo las aprobadas para SAGRILAFT. El resto de lo que trae el reporte de Tusdatos
(Sisben, RUAF, FOSYGA, tránsito, etc.) se descarta antes de guardar nada.

| Fuente | Persona | Empresa (NIT) |
|---|:---:|:---:|
| OFAC (Lista Clinton), por documento | ✓ | ✓ |
| OFAC, por nombre | ✓ | |
| Consejo de Seguridad de la ONU | ✓ | ✓ |
| INTERPOL | ✓ | |
| EUROPOL | ✓ | |
| Listas y PEP, por documento | ✓ | ✓ |
| Listas y PEP, por nombre | ✓ | ✓ |
| CIDOB, PEP a nivel mundial | ✓ | |
| Listas y PEP, función pública (Colombia) | ✓ | |
| Procuraduría General de la Nación | ✓ | ✓ |
| Contraloría General de la República | ✓ | ✓ |
| Policía Nacional | ✓ | |

Las listas restrictivas, las vinculantes y los PEP internacionales no son fuentes
aparte: vienen dentro de los registros de «Listas y PEP». La pantalla muestra en cada
registro el nombre de la lista y la categoría tal como los envía Tusdatos
(`NOMBRE_LISTA` y `CATEGORIA`, p. ej. «UK sanctions list · Listas restrictivas» o
«FBI Most Wanted · Noticias criminales»). El sistema no las reclasifica. Las consultas
anteriores a este cambio guardaban un código propio (`listas_restrictivas`, …) y se
siguen mostrando con esa etiqueta.

**CIDOB volvió (2026-12-01).** CIDOB informa líderes políticos de todo el mundo. Se había
retirado el 2026-11-30 pensando que la cubrían las «PEPS internacionales» de Listas y PEP, pero:

- Tusdatos confirmó que las listas en línea (OFAC, ONU, INTERPOL, EUROPOL, CIDOB…) y las
  precargadas (Listas y PEP) **se complementan**: unas buscan por nombre y otras por documento,
  y juntas dan más cobertura. Hay que dejar las dos.
- El reporte real visto en la plataforma web lista los países de esas PEPS internacionales
  (32) y **no incluye Estados Unidos ni Reino Unido**.

Las consultas admitidas mientras estuvo retirada (30-nov y 1-dic) no la tienen en su manifiesto
y se siguen mostrando sin ella. Una misma persona puede aparecer en una lista en línea y en Listas
y PEP: son dos registros y se revisan por separado.

## Cómo leer el resultado

Desde el 2026-11-25 Tusdatos tiene su propio formato de resultado (`tusdatos-1`, en
`backend/domain/listas/contratos_tusdatos.py`), separado del de la búsqueda propia sobre
archivos de listas: una entrada por fuente con su estado, sus registros con el detalle tal
como lo publica la fuente (sin aplanar ni recortar), los códigos de hallazgo que Tusdatos
asoció y, en PEP, la versión de la base y el resumen de listas si vienen. No lleva versiones
fijadas, hashes, puntajes ni motivos de comparación, que son de la búsqueda por archivos.
Cada registro se guarda como una coincidencia revisable. Las consultas anteriores conservan
el formato 2.0.

Cada fuente queda en uno de estos estados:

- **Con registro:** Tusdatos la revisó y encontró al menos un registro. Todos quedan en
  la fuente, también los que solo vienen marcados (ONU, INTERPOL, Contraloría) o como
  frase (Policía).
- **Sin registro:** Tusdatos la revisó y no encontró nada.
- **No consultada (pendiente):** Tusdatos no pudo consultarla. Si Tusdatos la da por
  operativa, se intenta una vez más en el momento, sin costo. Si dice que está caída, no
  se espera: la fuente queda con el motivo «caída o en mantenimiento» y la consulta cierra
  sin concluir, con el aviso de que se recuperará sola (ver
  [«Lo que quedó incompleto se recupera solo»](#lo-que-quedó-incompleto-se-recupera-solo)).
- **No incluida:** la fuente no vino en el reporte, por ejemplo porque no está en el
  plan contratado.

Los nombres de las fuentes y las descripciones de los hallazgos salen de los catálogos
oficiales de Tusdatos, guardados en `backend/infrastructure/listas/tusdatos/catalogos/`.
OFAC, ONU, INTERPOL, EUROPOL y PEP por función pública no tienen modelo publicado: su
detalle se muestra tal como llega y queda marcado como estructura no documentada.

Con eso, la consulta termina así:

- **Completada, sin candidatos:** todas las fuentes obligatorias se revisaron y no hubo
  registros.
- **Completada, con candidatos:** hay registros para revisar. Un candidato es una
  alerta, no una decisión: alguien tiene que confirmar si se trata de la misma persona.
  Cada registro se revisa por separado.
- **Parcial o no concluyente:** faltó alguna fuente obligatoria o pasó algo que impide
  afirmar que no hay registros. Hay que repetir la consulta o revisarla a mano.

Casos especiales:

- **PEP por función pública** solo viene en el reporte cuando hay un registro. Por eso,
  si no aparece, no impide concluir. Si aparece con error, sí lo impide. Esta regla se
  confirmará cuando haya credenciales reales.
- **Documento no validado:** a veces Tusdatos avisa que no pudo validar el documento
  contra la fuente oficial (por ejemplo, la cédula no coincide con la Registraduría). El
  portal lo muestra en rojo. Un «sin candidatos» con este aviso no es confiable:
  conviene revisar el número y el tipo de documento antes de darlo por bueno.

- **Documento no encontrado:** si Tusdatos responde a la consulta que no encontró el
  documento (por ejemplo, un NIT fuera del registro mercantil), la consulta se cierra con
  ese mensaje para que se revise el número antes de repetirla.

- **El documento del registro no es el consultado:** en «Listas y PEP», cada registro trae el
  documento de la persona en la lista (campo `ID`). Si no coincide con el consultado (lo normal en
  una búsqueda por nombre con homónimos), el portal lo marca en rojo, «El documento no coincide»,
  para que el revisor confirme si es la misma persona. En NIT se acepta el dígito de verificación.
- **Contraloría:** Tusdatos envía dos campos. `contraloria` solo dice si hay registro y
  `contraloria2` trae el detalle de los procesos de responsabilidad fiscal (modelo «Contraloria» de
  su documentación). Si llega el detalle, se muestra ese; si los dos solo marcan «hay registro»,
  cuenta como un registro, no como dos.
- **Nombre de la empresa:** en el reporte de NIT, Tusdatos envía el nombre como `razon_social` (no
  `nombre`). Se muestra en «Nombre según Tusdatos».

## Sin verificación previa del documento

Hasta el 2026-11-25, antes de consultar un NIT o una cédula de extranjería se llamaba a
`verify/nit` o `verify/ce`. Se retiró: no hace falta para consultar listas y no estaba
confirmado por escrito que no cobrara. Un documento inexistente lo informa la propia
consulta. Las consultas viejas pueden conservar el aviso «Documento no vigente».

El nivel de riesgo que calcula Tusdatos (alto, medio, bajo) se muestra solo como
referencia. Ese nivel depende de cómo esté configurada la cuenta en Tusdatos y no es
una decisión de cumplimiento.

## Créditos y consultas repetidas

Cada consulta nueva en Tusdatos gasta un crédito. Para no gastar de más:

- Si el mismo documento ya se consultó **en el mismo expediente** en las últimas
  6 horas, el portal muestra esa consulta en lugar de hacer otra (la más nueva: si ya hay una
  actualización, esa). Incluye la consulta que quedó sin concluir porque todas sus fuentes
  quedaron pendientes: el sistema la está siguiendo y repetirla gastaría otro crédito por lo
  mismo. Las demás consultas fallidas (titular que no autoriza, documento no encontrado…) no
  se reutilizan.
- Esta regla no cruza expedientes. Con cédulas, Tusdatos tampoco cobra si se repiten
  dentro de 6 horas.
- Para hacer una consulta nueva de todos modos existe el botón **«Forzar
  actualización»**. Solo lo ve el equipo revisor y pide confirmación.

Antes de cada consulta nueva, el sistema pregunta a Tusdatos (sin costo) dos cosas:

- **¿Hay fuentes caídas?** Solo para dejar constancia (evento `FUENTES_CAIDAS_AL_LANZAR`):
  desde el 2026-11-30 una fuente caída **no impide consultar**. Tusdatos recupera después
  las fuentes indisponibles sin cobrar otra consulta, así que bloquear solo obligaba a
  repetir la consulta más tarde con el mismo crédito.
- **¿Cuántos créditos quedan?** El saldo se publica como métrica
  (`TusdatosCreditosRestantes`) y, si baja de 100, queda un aviso en los registros. El
  umbral se cambia con `LISTAS_TUSDATOS_ALERTA_CREDITOS`. Esto nunca bloquea una consulta.

En el sandbox esta revisión no se hace: allí el estado de las fuentes es fijo
(Procuraduría aparece siempre en mantenimiento) y los créditos siempre son cero.

Si la cédula ya se había consultado en las últimas 6 horas, Tusdatos no la repite ni la
cobra, pero tampoco dice dónde está el reporte. El sistema lo busca en el historial de la
cuenta y sigue con ese. Si no lo encuentra, la consulta se cierra con un aviso que sugiere
«Forzar actualización».

Una consulta que se envió a Tusdatos pero cuya respuesta se perdió (caída de red,
reinicio del servidor) queda **indeterminada** y no se repite sola, porque pudo haber
gastado el crédito. Hay que revisarla y, si hace falta, forzar una nueva.

Si Tusdatos da la consulta por terminada pero luego no entrega su reporte (`report_json`
responde 400 «reporte no encontrado»), la consulta también queda **indeterminada**, con
el código `REPORTE_NO_ENTREGADO` y el mensaje «Tusdatos no entregó el reporte de esta
consulta…». No hay resultados por fuente ni PDF oficial. El sandbox lo hace siempre con
cédula de extranjería y pasaporte, porque solo tiene reportes de ejemplo para las cédulas
111 a 113 y el NIT 900000152.

Una consulta indeterminada no tiene resultado ni constancia técnica. Para que se pueda auditar,
su detalle muestra el **«Historial de eventos»** (desde el 2026-12-01): lo que el sistema registró
mientras la procesaba, en orden y sin posibilidad de cambios. Por ejemplo: «Consulta registrada»,
«Enviada al proveedor (con el servicio real de Tusdatos, aquí se consume el crédito)» y «Terminó sin
resultado (Código: REPORTE_NO_ENTREGADO)». Así se sabe si alcanzó a enviarse y pudo gastar un
crédito antes de decidir si se fuerza otra. Las demás consultas no cambian.

## Evidencias

- **PDF oficial de Tusdatos:** es el reporte oficial del proveedor y la descarga principal
  («Descargar PDF oficial», en «Reporte oficial de Tusdatos»). Trae datos de todas las
  fuentes del plan, no solo de las de SAGRILAFT. El sistema lo pide al cerrar la consulta
  (`/api/v2/report_pdf` o `report_nit_pdf`) y, si no llega, lo vuelve a pedir solo durante
  24 horas. Mientras no exista, la pantalla lo dice. El ambiente de pruebas de Tusdatos no
  entrega PDF, así que en staging nunca aparece.
- **Capturas de pantalla:** para OFAC (por documento y por nombre), ONU, INTERPOL,
  EUROPOL, Procuraduría y Policía, Tusdatos publica una foto de la página de la
  fuente tal como la vio al consultar. El sistema guarda una por fuente, con su huella, y
  se abre con «Ver captura de la fuente». No cuestan crédito. Si alguna no está, la
  consulta se cierra igual. Para apagarlas, `LISTAS_TUSDATOS_CAPTURAS=false`. Listas y PEP
  no tiene captura: su evidencia es el registro que trae el reporte. Si dos consultas
  reciben una imagen idéntica (siempre en el sandbox; en producción, por ejemplo, al forzar
  una consulta), las dos la conservan: comparten el mismo archivo custodiado (migración
  `o65e78f901ab`, 2026-11-27). Antes de ese cambio la segunda se quedaba sin captura.
- **Constancia técnica del sistema** (sección «Auditoría», generador
  `constancia-tusdatos-v3`): documento de auditoría interna de SAGRILAFT, **no el informe
  oficial**. La genera el sistema al cerrar cada consulta (la base de datos la exige para
  cerrar). Tiene dos tablas: los datos de la consulta (documento consultado, estado,
  conclusión del sistema, id del reporte en Tusdatos y huellas SHA-256 de la respuesta de
  Tusdatos y del resultado conservado) y el estado de cada fuente con su número de
  registros. No repite el detalle de los registros (está en la pantalla y en el PDF
  oficial) ni el registro en JSON: el resultado completo queda en la base de datos y las
  huellas permiten cotejarlo. Desde `v3` dice en qué ambiente de Tusdatos se hizo la consulta
  y, si fue el sandbox, lo advierte arriba: «CONSULTA DE PRUEBA». Las constancias anteriores
  conservan su versión (`v2`, sin el ambiente; `v1`, con JSON, antes del 2026-11-27).

Pueden abrir y descargar todo quienes tengan acceso al expediente (`acceso_clientes` o
`acceso_proveedores`, según su tipo). Cada descarga del PDF o de una captura queda registrada.
## Tiempos

Una consulta tarda en promedio un minuto. Si en 15 minutos Tusdatos no responde, la
consulta se cierra como no concluyente. Entre una consulta y la siguiente el sistema
espera 5 segundos, como pide Tusdatos.

## Lo que quedó incompleto se recupera solo

Lo que dice Tusdatos (artículo de ayuda
[«Recarga de fuentes indisponibles»](https://tusdatos-ayuda.freshdesk.com/support/solutions/articles/151000031728-recarga-de-fuentes-indisponibles)
y respuestas de Tusdatos del 2026-12-01 y del 2026-12-02, de palabra):

- Con los planes Blindado o **Cumplimiento 360**, si una fuente no responde, Tusdatos la reintenta
  sola **cada 15 minutos durante las primeras 72 horas** (3 días), sin costo, y completa **el mismo
  reporte**. El PDF también se actualiza: no se crea otro. **También aplica a las consultas hechas
  por API** (confirmado el 2026-12-02).
- Pasados esos 3 días, las recargas las tiene que pedir el cliente («Recargar reporte»; en la
  API, `/api/retry`). Tampoco cobran.
- La recarga **no toma otra consulta** y **solo valida las fuentes pendientes**: las que ya
  respondieron se quedan con la misma información.

Lo que hace el sistema (desde el 2026-12-01): aprovechar primero las recargas de Tusdatos y
guardar las propias para después.

1. **Durante la consulta** (plazo de 15 minutos) no se recarga nada. Si una fuente falla, la
   consulta cierra con ella pendiente y con el aviso «Fuentes pendientes…», que explica lo que
   sigue. Si Tusdatos la daba por caída, el motivo de la fuente lo dice.
2. **Después del cierre**, durante `LISTAS_TUSDATOS_DIAS_SEGUIMIENTO` días (7 por defecto, de
   1 a 30) contados desde el cierre de la consulta original, el sistema vuelve a leer el reporte
   (`report_json`, gratis) a la hora, a las 6 horas, a las 24 horas y luego una vez al día. La
   ventana tiene una hora de margen, para que la lectura del último día sí se haga.
   - Si alguna fuente pendiente ya llegó, crea una **actualización**: una consulta nueva
     enlazada a la anterior, marcada «actualizada por Tusdatos» en el historial, con el reporte
     completado, el PDF y las capturas. No vuelve a consultar ni gasta crédito.
   - Si no llegó nada, espera a la lectura siguiente. **El sistema no pide recargas por su cuenta**
     (decisión del 2026-12-02): las primeras **72 horas** (`LISTAS_TUSDATOS_DIAS_RECARGA_PROVEEDOR`,
     3 días) Tusdatos reintenta cada 15 minutos; después, las recargas las pide el equipo.
   - Si una fuente que estaba pendiente llega **con registros**, la actualización trae el
     aviso destacado «Hallazgo nuevo por recarga de Tusdatos» y el historial la marca
     **«HALLAZGO NUEVO: requiere revisión»**. Hay que revisarla aunque la consulta anterior
     ya se haya revisado. Por ahora el aviso solo está en el portal, no se envía correo.
3. **«Reintentar fuentes pendientes»** (portal, **desde la hora 72**; decisión del 2026-12-02).
   Las primeras 72 horas son de Tusdatos: el botón aparece deshabilitado («Tusdatos está
   reintentando estas fuentes por su cuenta cada 15 minutos…») y el servidor rechaza la petición.
   Después, quien tiene acceso al expediente pide la recarga (`/api/retry`) **cuando lo necesite**:
   - **Sin máximo de recargas**: el equipo no se queda sin forma de recuperar lo pendiente.
   - **30 minutos entre dos recargas de la misma persona consultada** (el mismo documento en el
     expediente). Cada persona del expediente tiene su propia espera: recargar a una no bloquea a
     las demás. El botón dice desde qué hora se puede pedir la siguiente.
   - **Si Tusdatos informa caídas todas las fuentes pendientes** (`sources/status`), no se pide la
     recarga (no serviría) y tampoco empieza la espera; el mensaje dice cuáles siguen caídas. En
     el sandbox el estado de las fuentes no se consulta.
   - Una a la vez por persona, y un doble clic no crea dos recargas.

   No es una consulta nueva ni gasta crédito (eso es «Forzar actualización»). Una recarga sola
   reintenta todas las fuentes pendientes de esa persona. Queda a nombre de quien la pidió y el
   historial la marca «reintento pedido en el portal»; al terminar se lee sola y, si algo llegó,
   trae el resultado (y «HALLAZGO NUEVO» si llegó con registros). Si Tusdatos la rechaza, el
   mensaje lo dice y se puede volver a pedir pasada la espera. También después del día 7. No se
   puede pedir si la consulta se hizo en otro ambiente de Tusdatos o si hay otra consulta de ese
   documento en curso o más reciente (se pide desde esa).
4. Las recargas automáticas que el sistema pidió entre el 2026-12-01 y el 2026-12-02 (y antes, la
   recarga inmediata) quedan en el historial como «recarga automática» y cuentan como recargas
   pedidas para esa persona.
5. **PDF y capturas que no llegaron** antes del cierre: se vuelven a pedir a los 10
   minutos, a la hora y a las 4 horas, y se suman como evidencia a la misma consulta. Las
   capturas solo se vuelven a pedir si no se alcanzaron a pedir; si Tusdatos dijo que no
   había, no se insiste.

La consulta anterior nunca cambia: lo que el revisor ya vio queda igual (también su PDF; el
actualizado queda en la actualización). El seguimiento lo continúa siempre la consulta más nueva
de ese documento en el expediente; si alguien volvió a consultarlo, se deja de seguir. Si Tusdatos
rechaza una recarga, el seguimiento deja de pedirlas (desde el portal se puede intentar otra,
dentro del máximo), pero sigue leyendo el reporte: una recuperación que falla no corta el
seguimiento. Lo que gasta crédito (una consulta que no alcanzó a enviarse, o que quedó
indeterminada) no se repite solo: lo decide una persona. Para apagar el seguimiento y la
evidencia tardía, `LISTAS_TUSDATOS_RECUPERAR=false` (el botón del portal sigue disponible).

**Por qué no se solapa con Tusdatos** (revisado el 2026-12-02): en las primeras 72 horas el
sistema no pide recargas ni deja pedirlas desde el portal, porque Tusdatos ya reintenta cada 15
minutos (unas 288 veces); solo mira el reporte 4 veces (1, 6, 24 y 48 horas), que es la única
forma de enterarse de lo que Tusdatos completó, porque no avisa. Las recargas del sistema empiezan
cuando terminan las de Tusdatos. Si Tusdatos cambiara su plazo, se ajusta con
`LISTAS_TUSDATOS_DIAS_RECARGA_PROVEEDOR` (con 0, el sistema pide sus recargas desde el cierre, en
las horas 0, 24 y 48, y el botón queda disponible desde el primer momento), sin cambiar código.

**Por confirmar con Tusdatos, por escrito:** los reintentos cada 15 minutos durante 72 horas (hoy
confirmados de palabra), en cuánto tiempo se regenera el PDF después de completar una fuente, y si
`/api/retry` tiene algún límite. En el sandbox no se puede ver: su reporte es fijo y `/api/retry` responde 404.

## Qué sabemos y de dónde sale

Revisado el 13-11-2026 contra dos documentos: la documentación de la API
(`openapi.json`, publicada en https://docs.tusdatos.co/redoc) y la propuesta comercial
«Cumplimiento 360» que envió Tusdatos. Lo que no aparece en ninguno de los dos queda
como «no documentado»: no se da por cierto hasta que Tusdatos lo confirme por escrito o
lo veamos con credenciales reales.

**Confirmado en la documentación**

| Dato | Dónde está |
|---|---|
| Cada consulta (`launch`) en producción gasta un crédito | `/api/launch`: «Cada petición realizada a este endpoint en producción, consume créditos» |
| Una cédula de ciudadanía repetida dentro de 6 horas no se cobra (sin `force`) | `/api/launch`, mismo texto. Solo lo dice para CC |
| `force: true` solo sirve para cédula de ciudadanía | `/api/launch`, ejemplo 127: «válido únicamente para este tipo de documento». Desde el 2026-11-29 el sistema solo envía `force` con CC; CE, NIT y pasaporte se consultan siempre desde cero |
| 5 segundos entre una consulta y la siguiente | `/api/launch` |
| El reintento de fuentes con error no gasta crédito | `/api/retry`: «sin descontar consultas del plan» |
| Reintentar con la fuente caída no sirve; hay que esperar | `/api/v1/sources/status`, tabla de estados: «Un reintento inmediato suele ser inútil» |
| Revisar el estado de las fuentes y el saldo no gasta crédito | `/api/v1/sources/status` («no consume créditos») y `/api/plans` |
| En la validación de PPT, la fecha incorrecta o el PPT no registrado sí se cobran | `/api/launch/verify/ppt`. Solo lo dice para PPT |

**Confirmado en la propuesta comercial**

| Dato | Dónde está |
|---|---|
| El plan ofrecido es «Cumplimiento 360», un paquete de 1.000 consultas | Página «Inversión» |
| El plan trae listas, antecedentes completos, validación detallada y reputacional. Rucom, ADRES (Fosyga), reputacional avanzado y CONTE cuestan aparte | Páginas «Nuestras fuentes» y «Fuentes adicionales» |
| Las consultas compradas se pueden usar hasta 2 años | «Términos y condiciones» |
| Si una falla externa impide consultar el 30 % o más de las fuentes, devuelven la parte proporcional | «Alcance del servicio» |
| Soporte de lunes a viernes, de 8:30 a. m. a 5:30 p. m. | «Alcance del servicio» |
| Para activar el servicio piden la política de tratamiento de datos personales de la empresa (Ley 1581) | Última página |
| El plan incluye «auto reintentos de fuentes» y monitoreo semanal de listas y PEP durante un año | «Servicios agregados» y «Valor agregado» |

**Confirmado por Tusdatos de palabra** (falta por escrito)

| Dato | Cuándo |
|---|---|
| Los «auto reintentos» de fuentes indisponibles se hacen cada 15 minutos durante las primeras 72 horas, sin costo, y completan el mismo reporte (PDF incluido) | 2026-12-01 y 2026-12-02 |
| Esos reintentos también aplican a las consultas hechas por API | 2026-12-02 |
| Después de las 72 horas, la recarga la pide el cliente (`/api/retry`), también sin costo | 2026-12-01 |
| La propuesta vencía el 22-07-2026 | Portada y página de aceptación |

Como la propuesta ya venció, el precio y las condiciones hay que pedirlos de nuevo.

**Visto con credenciales reales** (25-11-2026, cuenta de cortesía con 5 consultas)

| Dato | Cómo se vio |
|---|---|
| El usuario y la clave del portal sirven para la API (Basic Auth). El correo se escribió en minúsculas | `GET /api/plans/` respondió 200 |
| Crear API Tokens no está habilitado para nuestro cliente: hay que pedírselo a Tusdatos antes de producción | `POST /api/v1/auth/token` respondió 403 «El acceso a API Tokens no está disponible para tu cliente» |
| Producción exige la barra final en `/api/plans/` y `/api/v1/checks/` (sin ella responde 308). El sandbox hace lo contrario (307 hacia la ruta sin barra). El cliente sigue solo esas redirecciones, en el mismo host | Sondeo de rutas sin costo |
| `sources/status`, `results` y `report_json` responden sin redirección. `report_pdf` y `report_nit_pdf` dan 410 con un id inexistente | Mismo sondeo, con identificadores falsos |
| `/api/plans` responde una lista (una fila por compra) con `amount`, `purchase_amount` y `demo`; el sandbox, un objeto | `GET /api/plans/` |
| Si `/api/launch` también redirige no se pudo ver sin gastar: el cliente lo cubre igual | Pendiente de la primera consulta |

Tusdatos informó después que una cuenta demo no tiene API Token ni consultas por API: las 5 consultas de cortesía solo se usan en su portal web. Lo de arriba sigue sirviendo para cuando se contrate el plan.

**Respuestas de Tusdatos pendientes de tener por escrito** (13-11-2026)

- `verify/nit` y `verify/ce` no cobran crédito (ya no se usan: se retiraron el 2026-11-25).
- El documento inexistente (400), el titular que no autoriza (403) y la consulta con
  todas las fuentes en error sí cobran. Por eso hasta el 2026-11-30 no se lanzaba con
  fuentes caídas; con la recarga de fuentes indisponibles (sin costo) ya no hace falta.

Mientras no estén por escrito, se tratan como probables, no como seguras.

**No documentado (hay que preguntarlo)**

- Si se cobra al repetir dentro de 6 horas una cédula de extranjería, un pasaporte o un
  NIT. La regla de las 6 horas solo se menciona para la cédula de ciudadanía.
- Qué fuentes adicionales consulta Tusdatos cuando una CC lleva fecha de expedición, y si
  una fecha que no coincide hace fallar o cobrar la consulta (solo está documentado para PPT).
- Si la consulta servida desde la caché de 6 horas aparece en el historial
  (`/api/v1/checks`), si `check_id` es el mismo id que recibe `report_json` y en qué formato
  viene `created_at`. El esquema solo dice que son textos, y el ejemplo de la página web
  está relleno con «string». Ojo: `issued_date` es la fecha de expedición del documento;
  la de la consulta es `created_at`, que es la que usa el sistema.
- Cómo se envían `country` y `document_type` al historial. La documentación los marca como
  parámetros de ruta, pero la ruta escrita los pone después del `?`. El sistema los envía
  como `?country=CO&document_type=CC`. En el sandbox las dos formas responden 404, porque
  allí el historial no existe.
- Con qué códigos informa `sources/status` las fuentes de listas. Ya casi está resuelto:
  el catálogo de fuentes de Tusdatos (`/api/fuentes-colombia`, consultado en el sandbox el
  13-11-2026) trae los 12 códigos que usa el sistema, escritos igual (`ofac`, `lista_onu`,
  `peps`, `peps_funcion_publica`, `procuraduria`…). Las cuatro fuentes que hoy informa
  `sources/status` en el sandbox también salen de ese catálogo. Falta verlo con
  credenciales reales: el trabajador avisa si alguna no aparece.
- Si `/api/retry` tiene un límite de veces por reporte, un tiempo mínimo entre uno y otro
  o deja de servir pasado un tiempo. La documentación no pone ninguno, pero tampoco dice
  que no existan, y documenta un 400 sin explicar cuándo sale. Por eso el sistema se pone
  una espera de 30 minutos entre recargas de la misma persona, sin máximo (2026-12-02), y no insiste
  solo si Tusdatos responde con error: la recarga siguiente la pide el equipo.
- ~~Cómo funcionan los «auto reintentos» del plan~~. Resuelto con el artículo de ayuda
  «Recarga de fuentes indisponibles» (ver
  [«Lo que quedó incompleto se recupera solo»](#lo-que-quedó-incompleto-se-recupera-solo)):
  los hace Tusdatos y completa el mismo reporte. Dijeron (2026-12-01 y 2026-12-02) que son cada
  15 minutos durante 72 horas, que también aplican a consultas por API y que el PDF se actualiza;
  falta confirmarlo por escrito. El webhook `individualRetry` solo avisa cuando la
  recarga trae hallazgos nuevos, no cuando completa sin ellos: por eso el sistema relee el
  reporte en vez de esperar ese aviso.
- El «lanzamiento de fuente puntual» que nombra la nota de `sources/status`. No hay
  ninguna ruta documentada para eso.
- Cuánto tiempo guarda Tusdatos los reportes y PDF, y si se puede pedir que los borren.
- Si firman un contrato de transmisión de datos personales. La propuesta solo pide nuestra
  política de tratamiento.

## Quién puede usar las consultas

Desde el 2026-11-27, los mismos roles del portal interno (`acceso_clientes` y
`acceso_proveedores`) dan todas las funciones de listas: consultar («Generar reporte»), ver
resultados, descargar el PDF oficial de Tusdatos, las capturas y la constancia técnica,
registrar revisiones y forzar una consulta nueva. Cada persona solo alcanza los expedientes de
su tipo de acceso: quien tiene solo `acceso_clientes` no ve ni consulta expedientes de
proveedores, y al revés. No hacen falta los roles `listas_operador` ni `listas_revisor`.

## Tusdatos en producción contra el sandbox (modo de pruebas)

Desde el 2026-11-30 producción usa el ambiente de pruebas de Tusdatos para probar el flujo sin
gastar créditos: `PROVEEDOR_LISTAS_CAUTELA=sagrilaft`, `LISTAS_TUSDATOS_URL=http://docs.tusdatos.co`
y el secreto `sagrilaft/prod/tusdatos_credentials` con el usuario y la clave de pruebas que publica
Tusdatos. El portal muestra un aviso mientras la configuración apunte al sandbox. El sandbox solo
tiene datos para sus documentos de prueba (CC 111, 112, 113, 126, 128, NIT 900000152). Un
documento real no da resultado: la consulta queda indeterminada (`TRABAJO_PROVEEDOR_VENCIDO`), nunca
«sin candidatos».

**Riesgo de configuración:** los scripts `deploy:prod` y `diff:prod` de `infra/sagrilaft/package.json`
siguen pasando `-c proveedorListasCautela=deshabilitado`. Un `cdk deploy` con ellos apagaría
Tusdatos en producción (parámetro a `deshabilitado` y trabajador a 0). Hay que decidir si los
scripts pasan al sandbox o si producción vuelve a `deshabilitado`.

<a id="sandbox-y-servicio-real"></a>
## Sandbox y servicio real nunca se mezclan

Cada consulta guarda en su manifiesto, al admitirla y sin poder cambiarlo después, el ambiente
de Tusdatos al que se envió: `sandbox`, `produccion` (servicio real) o `pruebas` (pruebas
automáticas). Todas las consultas externas lo tienen desde el 2026-11-12. Con ese dato
(en staging desde el 2026-11-30; **producción aún no lo tiene**):

- **Reutilización de 6 horas:** solo dentro del mismo ambiente. Una consulta del sandbox nunca se
  entrega como respuesta del servicio real, ni al revés. Lo mismo en las consultas de grupo.
- **Consultas en curso al cambiar de ambiente** (por ejemplo, al pasar al servicio real con
  consultas del sandbox sin terminar): el trabajador no contacta al proveedor.
  - Sin enviar: se cierra como fallida, `AMBIENTE_PROVEEDOR_CAMBIADO`, sin gasto.
  - Ya enviada y sin resultado: queda indeterminada con el mismo código.
  - Con el resultado ya interpretado: se cierra con él, sin PDF ni capturas.

  En todos los casos el portal pide repetirla.
- **Recuperación después del cierre** (PDF, capturas y recargas): solo para consultas del
  ambiente actual.
- **Portal:** el historial marca «PRUEBA (sandbox)» en cada consulta de prueba. El resultado
  muestra «Ambiente de Tusdatos» y, si es sandbox, el aviso «CONSULTA DE PRUEBA». Depende de la
  consulta, no de la configuración actual, así que una consulta real vieja no aparece como de
  prueba aunque el sistema esté en sandbox.
- **Constancia:** `constancia-tusdatos-v3` incluye el ambiente y el mismo aviso.

Las consultas que se hagan con la versión de producción (`ea5c1dc`) también quedan marcadas en
la base, pero esa versión no muestra la marca ni la usa al reutilizar. Por eso, antes de pasar
producción al servicio real, hay que desplegar allí esta separación.

## Activar en producción

El código queda listo: producción admite Tusdatos y hoy lo usa contra el sandbox. Producción
acepta API Token (preferido) o usuario y clave del portal de Tusdatos (Basic Auth). Antes de
empezar: desplegar la [separación entre sandbox y servicio real](#sandbox-y-servicio-real).
Pasos el día de la compra, sin desarrollo:

1. **Credenciales.** Rellenar el secreto `sagrilaft/prod/tusdatos_credentials` con
   `{"token":"api_td_…","usuario":"","clave":""}` o, si Tusdatos no habilita tokens,
   `{"token":"","usuario":"<correo>","clave":"<clave>"}`. Nunca los dos a la vez.
2. **Cuenta de Tusdatos.** En su panel, categorizar como «alto» las fuentes SAGRILAFT
   (OFAC, ONU, PEP, Procuraduría, Contraloría, Policía…): no decide nada aquí, pero así el
   PDF oficial y su panel coinciden con el portal.
3. **Despliegue.** `cdk diff` de producción con `-c proveedorListasCautela=externo` y sin
   `tusdatosUrl` (el valor por defecto es `https://dash-board.tusdatos.co`): debe cambiar solo
   `LISTAS_TUSDATOS_URL`. La NAT ya está encendida y el trabajador ya corre con 1 tarea. Como
   cambia SSM, se aplica aparte de una release `compatible`. Los planes de release y los scripts
   `*:prod` deben llevar `proveedorListasCautela=externo` (hoy dicen `deshabilitado`, ver arriba).
   Reiniciar el backend y el trabajador para que lean el secreto nuevo.
4. **Primera consulta real** (gasta un crédito), con un documento autorizado. Comprobar:
   que llega el «PDF del proveedor» (`report_pdf`), el saldo (`plans`, métrica
   `TusdatosCreditosRestantes`), y si alguna fuente queda pendiente, que días después llegue
   la actualización (recarga automática de Tusdatos) o la recarga manual (`retry`).
5. **Alarma de créditos** sobre `TusdatosCreditosRestantes` (pendiente, ver abajo).

## Pendiente

- La búsqueda en el historial no se puede probar en el sandbox, porque allí no existe.
  Hay que confirmarla con credenciales reales (ver «No documentado» arriba).
- Tusdatos no publica con qué códigos informa el estado de OFAC, ONU, PEP y las demás
  listas. El sistema deja registrado cuáles faltan en la primera consulta real.
- Con credenciales reales falta verificar: el PDF, el reintento de fuentes fallidas (en
  especial horas después del cierre, que es lo que usa la recarga automática), la
  forma real de cada fuente, la regla de PEP por función pública y el aviso de documento
  no validado.
- Falta la alarma de CloudWatch sobre la métrica de créditos, para que el aviso le llegue
  a alguien y no se quede solo en los registros.
- La recarga gratuita (`/api/retry`) responde 404 en el sandbox (visto en staging): sin
  probar con el servicio real. En staging, «Reintentar fuentes pendientes» siempre termina en
  «Tusdatos no admitió la recarga».
- La recarga automática de Tusdatos (3 días, Cumplimiento 360), la actualización que crea el
  sistema al releer el reporte y las recargas pedidas desde el portal: probadas solo con respuestas
  grabadas. Con el servicio real, ver una consulta con una fuente pendiente que Tusdatos complete en
  sus 72 horas y otra que se complete con una recarga del sistema.
- El aviso «HALLAZGO NUEVO: requiere revisión» solo se ve en el portal. Si hace falta
  avisar por correo al equipo, es un cambio aparte.
- Desplegar en producción la [separación entre sandbox y servicio real](#sandbox-y-servicio-real)
  y el mensaje de reporte no entregado: están en staging desde el 2026-11-30; producción sigue en
  `ea5c1dc`, sin ellos.
- Para activarlo en staging, ver [operación, «En AWS»](OPERACION_PRUEBAS_Y_PENDIENTES.md#en-aws).
