# Consultas de listas con Tusdatos

Cómo funciona la consulta de listas con Tusdatos (la modalidad «externa») y qué falta
confirmar con el proveedor. Está pensada para quien revisa los resultados o atiende la
operación. Cómo está construido por dentro: [arquitectura, sección 11](ARQUITECTURA_LISTAS.md#11-cómo-se-añade-una-fuente-o-un-proveedor).

Revisada contra el código el 2026-12-04. Staging y producción usan esta modalidad **contra el
sandbox de Tusdatos**, su ambiente de pruebas: los resultados son de ejemplo y no gastan
créditos. Ninguno de los dos tiene todavía credenciales del servicio real
([P15](../produccion/PENDIENTES_PRODUCCION.md#p15)). Qué se probó y dónde:
[pruebas de punta a punta](PRUEBAS_E2E_TUSDATOS.md).

## Qué se consulta

Tusdatos busca por **número de documento**. Se aceptan cuatro tipos:

| Documento | Qué hace falta |
|---|---|
| Cédula de ciudadanía (CC) | El número. La fecha de expedición es opcional: con ella Tusdatos valida que coincida y consulta fuentes adicionales |
| Cédula de extranjería (CE) | El número y la fecha de expedición |
| Pasaporte | El número y el nombre completo |
| NIT | Solo el número, sin puntos ni dígito de verificación, como lo pide Tusdatos |

El número se envía sin puntos, comas, guiones ni espacios. En el NIT también se quita el dígito
de verificación cuando va separado por guion: «900.123.456-7» se envía como «900123456». Un dígito
pegado («9001234567») no se puede distinguir y se envía tal cual. Con esa misma forma se reconoce
el mismo documento al reutilizar, seguir o reintentar una consulta: «900000152», «900000152-1» y
«900.000.152-1» son el mismo NIT. El historial y el detalle muestran el número como se envió y,
si se escribió distinto, cómo se escribió.

Si falta algo, el portal rechaza la consulta antes de enviarla y no se gasta ningún crédito. El
nombre solo se pide con el pasaporte; en los demás casos Tusdatos lo resuelve por su cuenta.
País del documento y fecha de nacimiento no se piden porque Tusdatos no los usa.

En el portal hay un solo botón, **«Generar reporte»**. El equipo escribe a mano el tipo y el
número de documento (y la fecha de expedición o el nombre cuando aplican); no se toma nada del
expediente. Antes de consultar se muestra un resumen para confirmar los datos. Cada reporte
consulta un solo documento: para la contraparte y el representante legal se generan dos.

## Qué fuentes se revisan

Solo las aprobadas para SAGRILAFT. El resto de lo que trae el reporte de Tusdatos (Sisben, RUAF,
FOSYGA, tránsito, etc.) se descarta antes de guardar nada.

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

Las listas restrictivas, las vinculantes y los PEP internacionales no son fuentes aparte: vienen
dentro de los registros de «Listas y PEP». La pantalla muestra en cada registro el nombre de la
lista y la categoría tal como los envía Tusdatos, por ejemplo «UK sanctions list · Listas
restrictivas» o «FBI Most Wanted · Noticias criminales». El sistema no las reclasifica.

**Por qué se consulta CIDOB además de Listas y PEP.** Tusdatos explicó que las listas en línea
(OFAC, ONU, INTERPOL, EUROPOL, CIDOB…) y las precargadas (Listas y PEP) se complementan: unas
buscan por nombre y otras por documento. Además, los PEP internacionales de Listas y PEP cubren 32
países y no incluyen Estados Unidos ni Reino Unido. Una misma persona puede aparecer en una lista
en línea y en Listas y PEP: son dos registros y se revisan por separado.

## Cómo leer el resultado

Cada fuente queda en uno de estos estados:

- **Con registro:** Tusdatos la revisó y encontró al menos un registro. Se muestran todos,
  también los que solo vienen marcados (ONU, INTERPOL, Contraloría) o como frase (Policía).
- **Sin registro:** Tusdatos la revisó y no encontró nada.
- **No consultada (pendiente):** Tusdatos no pudo consultarla. La consulta cierra sin concluir y
  el sistema la sigue después ([«Lo que quedó incompleto»](#lo-que-quedó-incompleto)). Si Tusdatos
  la daba por caída, el motivo dice «caída o en mantenimiento».
- **No incluida:** la fuente no vino en el reporte, por ejemplo porque no está en el plan
  contratado.

Los registros se muestran con el detalle tal como lo publica cada fuente. Los nombres de las
fuentes y las descripciones de los hallazgos salen de los catálogos oficiales de Tusdatos. OFAC,
ONU, INTERPOL, EUROPOL y PEP por función pública no tienen modelo publicado: su detalle se muestra
tal como llega y queda marcado como estructura no documentada.

La consulta termina así:

- **Completada, sin candidatos:** todas las fuentes obligatorias se revisaron y no hubo registros.
- **Completada, con candidatos:** hay registros para revisar. Un candidato es una alerta, no una
  decisión: alguien tiene que confirmar si se trata de la misma persona. Cada registro se revisa
  por separado.
- **Parcial o no concluyente:** faltó alguna fuente obligatoria o pasó algo que impide afirmar que
  no hay registros.

Casos especiales:

- **PEP por función pública** solo viene en el reporte cuando hay un registro. Si no aparece, no
  impide concluir; si aparece con error, sí. Es una regla provisional hasta verla con credenciales
  reales.
- **Documento no validado:** a veces Tusdatos avisa que no pudo validar el documento contra la
  fuente oficial (por ejemplo, la cédula no coincide con la Registraduría). El portal lo muestra en
  rojo. Un «sin candidatos» con este aviso no es confiable: hay que revisar el número y el tipo de
  documento.
- **Documento no encontrado:** si Tusdatos no encuentra el documento (por ejemplo, un NIT fuera del
  registro mercantil), la consulta se cierra con ese mensaje para revisar el número antes de
  repetirla.
- **El documento del registro no es el consultado:** en «Listas y PEP», cada registro trae el
  documento de la persona en la lista. Si no coincide con el consultado (lo normal en una búsqueda
  por nombre con homónimos), el portal lo marca en rojo, «El documento no coincide», para que el
  revisor confirme si es la misma persona. En el NIT se acepta el dígito de verificación.
- **Contraloría:** Tusdatos envía dos campos, uno que solo dice si hay registro y otro con el
  detalle de los procesos de responsabilidad fiscal. Si llega el detalle, se muestra ese; si los
  dos solo marcan «hay registro», cuenta como un registro, no como dos.
- **Nombre de la empresa:** en el reporte de NIT se muestra en «Nombre según Tusdatos».

El nivel de riesgo que calcula Tusdatos (alto, medio, bajo) se muestra solo como referencia.
Depende de cómo esté configurada la cuenta en Tusdatos y no es una decisión de cumplimiento.

## Créditos y consultas repetidas

Cada consulta nueva en Tusdatos gasta un crédito. Para no gastar de más:

- Si el mismo documento ya se consultó **en el mismo expediente** en las últimas 6 horas, el
  portal muestra esa consulta en lugar de hacer otra (la más nueva, si ya tiene una
  actualización). Eso incluye la que quedó sin concluir porque todas sus fuentes quedaron
  pendientes: el sistema la está siguiendo y repetirla gastaría otro crédito. Las demás consultas
  fallidas (titular que no autoriza, documento no encontrado…) no se reutilizan.
- Esta regla no cruza expedientes, para no mostrar un resultado a quien no tiene acceso a ese
  expediente.
- Para hacer una consulta nueva de todos modos está el botón **«Forzar actualización»**, que pide
  confirmación.

Antes de cada consulta nueva, el sistema le pregunta a Tusdatos, sin costo:

- **Si hay fuentes caídas.** Solo para dejar constancia: una fuente caída **no impide consultar**,
  porque Tusdatos recupera después las fuentes indisponibles sin cobrar otra consulta.
- **Cuántos créditos quedan.** El saldo se publica como métrica (`TusdatosCreditosRestantes`) y, si
  baja de 100, queda un aviso en los registros. El umbral se cambia con
  `LISTAS_TUSDATOS_ALERTA_CREDITOS`. Nunca bloquea una consulta. Todavía no hay una alarma que
  avise a alguien ([P15](../produccion/PENDIENTES_PRODUCCION.md#p15)).

En el sandbox estas dos preguntas no se hacen: allí el estado de las fuentes es fijo y los
créditos siempre son cero.

Con cédula de ciudadanía, Tusdatos no repite ni cobra una consulta hecha en las últimas 6 horas,
pero tampoco dice dónde está el reporte. El sistema lo busca en el historial de la cuenta y sigue
con ese. Si no lo encuentra, la consulta se cierra con un aviso que sugiere «Forzar
actualización». Con los demás documentos, cada consulta empieza desde cero.

**Consultas indeterminadas.** Una consulta queda indeterminada, y no se repite sola, cuando:

- se envió a Tusdatos pero la respuesta se perdió (caída de red, reinicio del servidor): pudo
  haber gastado el crédito;
- Tusdatos la dio por terminada pero no entregó su reporte («Tusdatos no entregó el reporte de esta
  consulta…»). No hay resultados por fuente ni PDF oficial. El sandbox lo hace siempre con cédula
  de extranjería y pasaporte, porque solo tiene reportes de ejemplo para las cédulas 111 a 113 y
  el NIT 900000152.

Hay que revisarla y, si hace falta, forzar una nueva. Como no tiene resultado, su detalle muestra
el **«Historial de eventos»**: lo que el sistema registró mientras la procesaba, en orden y sin
posibilidad de cambios. Por ejemplo: «Consulta registrada», «Enviada al proveedor (con el servicio
real de Tusdatos, aquí se consume el crédito)» y «Terminó sin resultado». Así se sabe si alcanzó a
enviarse antes de decidir si se fuerza otra.

## Evidencias

- **PDF oficial de Tusdatos:** es el reporte oficial del proveedor y la descarga principal
  («Descargar PDF oficial», en «Reporte oficial de Tusdatos»). Trae datos de todas las fuentes
  del plan, no solo de las de SAGRILAFT. El sistema lo pide al cerrar la consulta; si no llega, lo
  vuelve a pedir a los 10 minutos, a la hora y a las 4 horas. Mientras no exista, la pantalla lo
  dice. El sandbox no entrega PDF, así que en staging nunca aparece.
- **Capturas de pantalla:** para OFAC (por documento y por nombre), ONU, INTERPOL, EUROPOL,
  CIDOB, Procuraduría y Policía, Tusdatos publica una foto de la página de la fuente tal como la vio al
  consultar. El sistema guarda una por fuente, con su huella, y se abre con «Ver captura de la
  fuente». No cuestan crédito. Si alguna no está, la consulta se cierra igual. Las que no se
  alcanzaron a pedir se piden después, junto con el PDF; si Tusdatos dijo que no había, no se
  insiste. Listas y PEP no tiene captura: su evidencia es el registro que trae el reporte. Si
  dos consultas reciben una imagen idéntica, las dos la conservan. Para apagarlas,
  `LISTAS_TUSDATOS_CAPTURAS=false`.
- **Constancia técnica del sistema** (sección «Auditoría»): documento de auditoría interna de
  SAGRILAFT, **no el informe oficial**. Se genera al cerrar cada consulta. Tiene dos tablas: los
  datos de la consulta (documento, estado, conclusión, id del reporte en Tusdatos, ambiente de
  Tusdatos y las huellas de la respuesta y del resultado guardado) y el estado de cada fuente con
  su número de registros. No repite el detalle de los registros: está en la pantalla y en el PDF
  oficial. Si la consulta fue al sandbox, lo advierte arriba: «CONSULTA DE PRUEBA».

Pueden abrir y descargar todo quienes tengan acceso al expediente
([quién puede usar las consultas](#quién-puede-usar-las-consultas)). Cada descarga del PDF o de
una captura queda registrada.

## Tiempos

Una consulta tarda en promedio un minuto. Si en 15 minutos Tusdatos no responde, la consulta se
cierra como no concluyente. Entre una consulta y la siguiente el sistema espera 5 segundos, como
pide Tusdatos.

<a id="lo-que-quedó-incompleto-se-recupera-solo"></a>
## Lo que quedó incompleto

**Lo que hace Tusdatos** (artículo de ayuda
[«Recarga de fuentes indisponibles»](https://tusdatos-ayuda.freshdesk.com/support/solutions/articles/151000031728-recarga-de-fuentes-indisponibles)
y respuestas de palabra del 2026-12-01 y del 2026-12-02):

- Con los planes Blindado o Cumplimiento 360, si una fuente no responde, Tusdatos la reintenta
  sola **cada 15 minutos durante las primeras 72 horas**, sin costo, y completa **el mismo
  reporte**. El PDF también se actualiza. Aplica también a las consultas hechas por API.
- Pasadas las 72 horas, las recargas las pide el cliente. Tampoco cobran.
- Una recarga no gasta otra consulta y solo valida las fuentes pendientes.

**Lo que hace el sistema:**

1. **Durante la consulta** no se recarga nada. Si una fuente falla, la consulta cierra con ella
   pendiente y con el aviso «Fuentes pendientes…», que explica lo que sigue.
2. **Después del cierre**, durante 7 días (`LISTAS_TUSDATOS_DIAS_SEGUIMIENTO`, de 1 a 30), el
   sistema vuelve a leer el reporte de Tusdatos, gratis, a la hora, a las 6 horas, a las 24 horas y
   luego una vez al día.
   - Si alguna fuente pendiente ya llegó, crea una **actualización**: una consulta nueva enlazada a
     la anterior, marcada «actualizada por Tusdatos» en el historial, con el reporte completado, el
     PDF y las capturas. No gasta crédito.
   - Si no llegó nada, espera a la lectura siguiente. **El sistema nunca pide recargas por su
     cuenta.**
   - Si una fuente pendiente llega **con registros**, la actualización trae el aviso «Hallazgo
     nuevo por recarga de Tusdatos» y el historial la marca **«HALLAZGO NUEVO: requiere
     revisión»**. Hay que revisarla aunque la consulta anterior ya se haya revisado. El aviso solo
     está en el portal; no se envía correo.
3. **«Reintentar fuentes pendientes»**, en el portal, **desde la hora 72**. Antes, el botón aparece
   deshabilitado y explica que Tusdatos está reintentando por su cuenta. Después, quien tiene acceso
   al expediente pide la recarga cuando la necesite:
   - **Sin máximo de recargas.**
   - **30 minutos entre dos recargas de la misma persona consultada.** Cada persona del expediente
     tiene su propia espera. El botón dice desde qué hora se puede pedir la siguiente.
   - **Si Tusdatos informa caídas todas las fuentes pendientes**, no se pide la recarga y tampoco
     empieza la espera; el mensaje dice cuáles siguen caídas.
   - Una a la vez por persona, y un doble clic no crea dos recargas.

   No es una consulta nueva ni gasta crédito (eso es «Forzar actualización»). Queda a nombre de
   quien la pidió y el historial la marca «reintento pedido en el portal». Al terminar se lee sola
   y, si algo llegó, trae el resultado (y «HALLAZGO NUEVO» si llegó con registros). Si Tusdatos la
   rechaza, el mensaje lo dice y se puede volver a pedir pasada la espera, también después del día
   7. No se puede pedir si hay otra consulta de ese documento en curso o más reciente (se pide
   desde esa) ni si la consulta se hizo en otro ambiente de Tusdatos.

La consulta anterior nunca cambia: lo que el revisor ya vio queda igual, también su PDF. El
seguimiento lo hace siempre la consulta más nueva de ese documento en el expediente. Lo que gasta
crédito (una consulta que no alcanzó a enviarse o que quedó indeterminada) nunca se repite solo:
lo decide una persona. Para apagar el seguimiento y la evidencia tardía,
`LISTAS_TUSDATOS_RECUPERAR=false`; el botón del portal sigue disponible.

**Por qué no se cruza con Tusdatos:** en las primeras 72 horas Tusdatos ya reintenta cada 15
minutos (unas 288 veces), así que el sistema no pide recargas; solo lee el reporte, que es la única
forma de enterarse de lo que Tusdatos completó, porque no avisa. Si Tusdatos cambiara ese plazo,
se ajusta con `LISTAS_TUSDATOS_DIAS_RECARGA_PROVEEDOR` (3 días por defecto), sin cambiar código.

## Qué sabemos y de dónde sale

Las fuentes son la documentación de la API (`openapi.json`, publicada en
https://docs.tusdatos.co/redoc, revisada el 2026-11-13 y el 2026-12-02) y la propuesta comercial
«Cumplimiento 360». Lo que no aparece en ninguna de las dos queda como «no documentado» hasta que
Tusdatos lo confirme por escrito o se vea con credenciales reales.

**Confirmado en la documentación**

| Dato | Dónde está |
|---|---|
| Cada consulta (`launch`) en producción gasta un crédito | `/api/launch`: «Cada petición realizada a este endpoint en producción, consume créditos» |
| Una cédula de ciudadanía repetida dentro de 6 horas no se cobra (sin `force`) | `/api/launch`, mismo texto. Solo lo dice para CC |
| `force: true` solo sirve para cédula de ciudadanía | `/api/launch`, ejemplo 127. El sistema solo lo envía con CC |
| 5 segundos entre una consulta y la siguiente | `/api/launch` |
| La recarga de fuentes con error no gasta crédito | `/api/retry`: «sin descontar consultas del plan» |
| Recargar con la fuente caída no sirve; hay que esperar | `/api/v1/sources/status`: «Un reintento inmediato suele ser inútil» |
| Revisar el estado de las fuentes y el saldo no gasta crédito | `/api/v1/sources/status` y `/api/plans` |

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
| La propuesta vencía el 2026-07-22: precio y condiciones hay que pedirlos de nuevo | Portada y página de aceptación |

**Dicho por Tusdatos de palabra** (falta tenerlo por escrito; mientras tanto se trata como probable)

| Dato | Cuándo |
|---|---|
| Los «auto reintentos» se hacen cada 15 minutos durante las primeras 72 horas, sin costo, completan el mismo reporte (PDF incluido) y aplican también a consultas por API | 2026-12-01 y 2026-12-02 |
| Después de las 72 horas, la recarga la pide el cliente, también sin costo | 2026-12-01 |
| El documento inexistente, el titular que no autoriza y la consulta con todas las fuentes en error sí cobran | 2026-11-13 |

**Visto con una cuenta real** (2026-11-25, cuenta de cortesía con 5 consultas)

| Dato | Cómo se vio |
|---|---|
| El usuario y la clave del portal sirven para la API (Basic Auth). El correo se escribe en minúsculas | `GET /api/plans/` respondió 200 |
| Crear API Tokens no está habilitado para nuestro cliente: hay que pedírselo a Tusdatos | `POST /api/v1/auth/token` respondió 403 |
| El servicio real exige la barra final en `/api/plans/` y `/api/v1/checks/`; el sandbox, lo contrario. El cliente sigue esas redirecciones en el mismo dominio | Prueba de rutas sin costo |
| `/api/plans` responde una lista (una fila por compra); el sandbox, un objeto | `GET /api/plans/` |

Tusdatos aclaró después que una cuenta de cortesía no permite consultas por API: sus 5 consultas
solo se usan en el portal web. Lo de arriba sigue sirviendo para cuando se contrate.

**No documentado (hay que preguntarlo)**

- Si se cobra al repetir dentro de 6 horas una cédula de extranjería, un pasaporte o un NIT. La
  regla de las 6 horas solo se menciona para la cédula de ciudadanía.
- Qué fuentes adicionales consulta Tusdatos cuando una CC lleva fecha de expedición, y si una fecha
  que no coincide hace fallar o cobrar la consulta.
- Si la consulta servida desde la caché de 6 horas aparece en el historial de la cuenta
  (`/api/v1/checks`), si su `check_id` es el mismo id que recibe `report_json` y en qué formato
  viene `created_at`. En el sandbox el historial no existe.
- Cómo se envían `country` y `document_type` al historial. La documentación los marca como
  parámetros de ruta, pero la ruta escrita los pone después del `?`. El sistema los envía como
  `?country=CO&document_type=CC`.
- Con qué códigos informa `sources/status` las fuentes de listas. El catálogo de fuentes de
  Tusdatos trae los 12 códigos que usa el sistema, escritos igual; falta verlo con credenciales
  reales. El trabajador deja registrado cuáles no aparecen.
- Si `/api/retry` tiene un límite de veces por reporte, un tiempo mínimo entre una y otra, o deja
  de servir pasado un tiempo. Por eso el sistema se pone una espera de 30 minutos por persona.
- En cuánto tiempo se regenera el PDF después de completar una fuente.
- El webhook `individualRetry` solo avisa cuando la recarga trae hallazgos nuevos, no cuando
  completa sin ellos. Por eso el sistema lee el reporte en vez de esperar ese aviso.
- El «lanzamiento de fuente puntual» que nombra la nota de `sources/status`: no hay ninguna ruta
  documentada para eso.
- Cuánto tiempo guarda Tusdatos los reportes y PDF, y si se puede pedir que los borren.
- Si firman un contrato de transmisión de datos personales. La propuesta solo pide nuestra
  política de tratamiento.

## Quién puede usar las consultas

Los roles del portal interno `acceso_clientes` y `acceso_proveedores` dan todas las funciones de
listas: consultar, ver resultados, descargar el PDF oficial, las capturas y la constancia,
registrar revisiones, forzar una consulta nueva y reintentar fuentes pendientes. Cada persona solo
alcanza los expedientes de su tipo de acceso. Detalle por rol:
[arquitectura, sección 8](ARQUITECTURA_LISTAS.md#8-seguridad-y-permisos).

## El sandbox en producción

Producción consulta el sandbox de Tusdatos desde el 2026-11-30, para probar el flujo sin gastar
créditos. La configuración está en [Configuración en AWS](../produccion/configuracion/MATRIZ_AWS_CONFIG.md#listas-cautelares).
Mientras apunte al sandbox, el portal muestra un aviso. El sandbox solo tiene datos para sus
documentos de prueba (CC 111, 112, 113, 126 y 128, y NIT 900000152). Un documento real no da
resultado: la consulta queda indeterminada, nunca «sin candidatos».

<a id="sandbox-y-servicio-real"></a>
## Sandbox y servicio real nunca se mezclan

Cada consulta guarda, al admitirla y sin poder cambiarlo después, el ambiente de Tusdatos al que
se envió: `sandbox`, `produccion` (servicio real) o `pruebas` (pruebas automáticas). Con ese dato,
en staging y en producción:

- **Reutilización de 6 horas:** solo dentro del mismo ambiente. Una consulta del sandbox nunca se
  entrega como respuesta del servicio real, ni al revés.
- **Consultas en curso al cambiar de ambiente** (por ejemplo, al pasar al servicio real con
  consultas del sandbox sin terminar): el sistema no vuelve a contactar a Tusdatos.
  - Si no se había enviado, se cierra como fallida, sin gasto.
  - Si ya se envió y no tiene resultado, queda indeterminada.
  - Si el resultado ya se había leído, se cierra con él, sin PDF ni capturas.

  En todos los casos el portal pide repetirla.
- **Lo que se recupera después del cierre** (PDF, capturas y recargas): solo para consultas del
  ambiente actual.
- **Portal:** el historial marca «PRUEBA (sandbox)» en cada consulta de prueba, y el resultado
  muestra «Ambiente de Tusdatos» y el aviso «CONSULTA DE PRUEBA». Depende de la consulta, no de la
  configuración actual.
- **Constancia:** incluye el ambiente y el mismo aviso.

## Activar en producción

El código ya está listo: producción admite Tusdatos y acepta API Token (preferido) o el usuario y
la clave del portal de Tusdatos. Pasos el día de la compra, sin desarrollo:

1. **Credenciales.** Llenar el secreto `sagrilaft/prod/tusdatos_credentials` con
   `{"token":"api_td_…","usuario":"","clave":""}` o, si Tusdatos no habilita tokens,
   `{"token":"","usuario":"<correo>","clave":"<clave>"}`. Nunca los dos a la vez.
2. **Cuenta de Tusdatos.** En su panel, categorizar como «alto» las fuentes de SAGRILAFT (OFAC,
   ONU, PEP, Procuraduría, Contraloría, Policía…). No decide nada en el sistema, pero así el PDF
   oficial y su panel coinciden con el portal.
3. **Configuración.** `cdk diff` de producción con `-c proveedorListasCautela=externo` y sin
   `tusdatosUrl` (el valor por defecto es el servicio real): solo debe cambiar la dirección de
   Tusdatos. Se aplica aparte de una release. Antes hay que corregir los scripts y el ejemplo de
   plan que todavía dicen `deshabilitado` ([P15](../produccion/PENDIENTES_PRODUCCION.md#p15)).
   Reiniciar el backend y el trabajador para que lean el secreto nuevo.
4. **Primera consulta real** (gasta un crédito), con un documento autorizado. Comprobar que llega
   el PDF oficial, que se publica el saldo de créditos y, si alguna fuente queda pendiente, que
   días después llegue la actualización o funcione la recarga desde el portal.
5. **Alarma de créditos** sobre `TusdatosCreditosRestantes` ([P15](../produccion/PENDIENTES_PRODUCCION.md#p15)).

Los pasos 1 y 3 se hacen en producción, que va a la cuenta nueva: allí todavía no hay permisos
(ticket #209804) ([detalle](../produccion/configuracion/MATRIZ_AWS_CONFIG.md#qué-puede-hacer-hoy-el-rol-del-equipo)).

## Pendiente

Lo que solo se puede comprobar con credenciales reales o con una respuesta de Tusdatos. Las tareas
del proyecto están en [P15](../produccion/PENDIENTES_PRODUCCION.md#p15) y en
[operación de listas](OPERACION_PRUEBAS_Y_PENDIENTES.md#7-pendientes).

- Pedir por escrito lo que Tusdatos dijo de palabra (tabla de arriba) y responder lo «no
  documentado».
- Ver con el servicio real: el PDF oficial, la búsqueda en el historial de la cuenta, la forma real
  de cada fuente, la regla de PEP por función pública, el aviso de documento no validado y los
  códigos de estado de las fuentes.
- Ver una consulta con una fuente pendiente que Tusdatos complete en sus 72 horas, y otra que se
  complete con una recarga pedida desde el portal. Hoy solo se probó con respuestas grabadas: en
  el sandbox el reporte es fijo y la recarga responde 404, así que en staging «Reintentar fuentes
  pendientes» siempre termina en «Tusdatos no admitió la recarga».
- Si hace falta avisar por correo un «HALLAZGO NUEVO», es un cambio aparte.
