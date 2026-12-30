# Pruebas de punta a punta de la consulta con Tusdatos

Recorrido completo de una consulta de listas en modalidad externa: el equipo la pide en el
portal, el trabajador la envía a Tusdatos, el sistema interpreta el reporte y el portal muestra
el resultado, las evidencias y la constancia.

Cómo leer este documento:

- **Ejecutada** quiere decir que alguien hizo la acción y se vio el resultado. Revisar el código no
  cuenta como prueba.
- Cada ambiente tiene su propia columna. Lo que no se ejecutó dice por qué y qué hace falta.
- Funcionamiento y reglas: [TUSDATOS.md](TUSDATOS.md). Comandos de todas las pruebas del módulo:
  [operación, sección 4](OPERACION_PRUEBAS_Y_PENDIENTES.md#4-cómo-se-prueba).

Revisado el 2026-12-04. Los escenarios contra el sandbox real se corrieron por última vez el
2026-12-01; las pruebas del botón «Reintentar fuentes pendientes» con respuestas grabadas, el
2026-12-02, con las reglas que están hoy en staging y producción (`1aa4f89` / `9ba756e`): sin
recargas automáticas, botón desde la hora 72, sin máximo y con 30 minutos entre recargas de la
misma persona.

## Niveles de prueba

| Nivel | Qué cubre | Qué no cubre | Cómo se corre |
|---|---|---|---|
| Local, respuestas grabadas | API con JWT firmado → admisión → trabajador → resultado, historial, evidencias y constancia, sobre PostgreSQL desechable. Tusdatos simulado con respuestas grabadas del sandbox | La red y el portal en un navegador | `scripts/validacion/probar_listas_postgres.py … --seleccion test_externo_tusdatos` |
| Local, sandbox real | El mismo recorrido, pero cada llamada va al sandbox público de Tusdatos (`docs.tusdatos.co` y `static.tusdatos.co`) | El portal en un navegador | `… --tusdatos-sandbox-vivo --seleccion sandbox_vivo`. Deja `e2e_sandbox_vivo.jsonl` con la entrada, lo esperado y lo obtenido de cada escenario |
| Portal local | Que la pantalla muestre la marca de prueba y el ambiente | Datos de una consulta real | Render del componente con React en el servidor (no hay pruebas propias del portal: [P19](../produccion/PENDIENTES_PRODUCCION.md#p19)) |
| Staging | Lo desplegado, con el sandbox | El caso exitoso de la recarga (el sandbox responde 404) | Portal de staging con un usuario de Keycloak ([estado](#staging)) |
| Producción | Lo desplegado, con el sandbox | — | Portal de producción; **no ejecutada** ([qué falta](#produccion)) |

## Escenarios

Expediente de prueba: persona jurídica, NIT 900000152, representante con CC 111. Los documentos
son los de prueba que publica Tusdatos; el sandbox no tiene datos de nadie real.

| # | Datos | Acción | Qué debe mostrar el sistema | Local, sandbox real (2026-12-01) |
|---|---|---|---|---|
| E1 | CC 111, expedición 2014-12-01 | «Generar reporte» | Completada, «Candidatos para revisión humana», registros en 12 fuentes (con CIDOB), capturas, constancia, **marca «PRUEBA (sandbox)»**, sin PDF oficial (el sandbox no lo entrega) | ✅ Completada, con candidatos en 12 fuentes y constancia. Ambiente `sandbox`. Sin PDF |
| E2 | CC 112 | «Generar reporte» | Completada, «Sin candidatos en las fuentes consultadas», marca de prueba | ✅ Completada, sin candidatos, 6 capturas. Titular según Tusdatos: «MIGUEL FERNANDO PEREZ GOMEZ» |
| E3 | CC 113 | «Generar reporte» | No concluyente: fuentes no consultadas; **no** recarga durante la consulta; aviso que explica que Tusdatos reintenta las primeras 72 horas; botón «Reintentar fuentes pendientes» deshabilitado hasta la hora 72 | ✅ Fallida, no concluyente, código `FUENTES_NO_CONSULTADAS`, 12 fuentes no consultadas, sin `/api/retry` |
| E4 | NIT 900.000.152-1 (con dígito de verificación) | «Generar reporte» | Envía «900000152» (sin puntos ni dígito); completada; sin PDF. Consultar después «900000152» en el mismo expediente reutiliza esta consulta | ✅ Completada, sin candidatos, 3 capturas (ONU, OFAC y Procuraduría). Sin PDF |
| E5 | CE 960696, expedición 2001-11-01 | «Generar reporte» | Indeterminada: «Tusdatos no entregó el reporte…»; sin fuentes ni PDF; «Historial de eventos»: registrada, enviada al proveedor, terminó sin resultado (`REPORTE_NO_ENTREGADO`) | ✅ Indeterminada, `REPORTE_NO_ENTREGADO`, sin fuentes |
| E6 | Pasaporte 381310014, «JUAN PEREZ PEREZ» | «Generar reporte» | Igual que E5 | ✅ Igual que E5 |
| E7 | CC 128 | «Generar reporte» | Fallida: el titular no autoriza la consulta | ✅ Fallida, `TITULAR_NO_AUTORIZA` |
| E8 | CC 126 | «Generar reporte» | Fallida: Tusdatos devolvió una consulta en caché sin referencia (el sandbox no tiene historial) | ✅ Fallida, `RESULTADO_EN_CACHE_SIN_REFERENCIA` |
| E9 | CC 79123456 (no es de prueba) | «Generar reporte» | No debe concluir «sin candidatos»: el sandbox no conoce el documento | ✅ Indeterminada, `TRABAJO_PROVEEDOR_VENCIDO` (el sandbox no da resultado). El mensaje habla de vencimiento, no de «documento fuera del sandbox» |
| E10 | CC 112 dos veces seguidas | «Generar reporte» ×2 | La segunda muestra la misma consulta, avisa que se reutilizó y no lanza otra | ✅ Misma consulta, `reutilizada: true`, una sola consulta en la base |
| E11 | Expediente completo | Consulta de grupo (contraparte y representante) | Dos consultas: NIT y CC 111, ambas en sandbox | ✅ NIT completada sin candidatos; CC 111 completada con candidatos |
| E12 | CC 112 | Descargar la constancia de «Auditoría» | PDF con «CONSULTA DE PRUEBA» y «Ambiente de Tusdatos: Pruebas (sandbox)», generador `constancia-tusdatos-v3` | ✅ Correcto |

Estos 12 escenarios también corren con respuestas grabadas (`test_externo_tusdatos.py`), junto
con los de fallas que el sandbox no produce a pedido: sin red, caída del trabajador al lanzar,
plazo de 15 minutos, fuentes caídas (que ya no impiden consultar), créditos y seguimiento de
fuentes pendientes después del cierre: actualización cuando Tusdatos completa su reporte (con el
aviso de hallazgo nuevo), ninguna recarga del sistema (solo relecturas), lectura
del día 7 y fin del seguimiento.

### «Reintentar fuentes pendientes» (respuestas grabadas, 2026-12-01)

El sandbox no sirve para el caso exitoso: su `/api/retry` responde siempre 404. Estas pruebas
corren con respuestas grabadas (`test_externo_tusdatos.py`).

| # | Situación | Qué debe pasar | Resultado |
|---|---|---|---|
| R0 | CC con todas las fuentes pendientes, antes de la hora 72 | El botón aparece deshabilitado con «Tusdatos está reintentando estas fuentes por su cuenta cada 15 minutos…» y la fecha (cierre + 72 h); la petición responde 409; ninguna llamada a Tusdatos | ✅ (2026-12-02) |
| R1 | CC con todas las fuentes pendientes, desde la hora 72 | El detalle ofrece el botón. Al pulsarlo: `/api/retry` sobre el mismo reporte, ningún `launch`, consulta enlazada a nombre de quien la pidió, aviso «Recarga pedida desde el portal…», historial «reintento pedido en el portal» | ✅ (2026-12-02) |
| R2 | Doble clic (misma clave) y otro clic mientras la recarga está en curso | La misma recarga; el segundo clic responde 409 «en curso» | ✅ |
| R3 | Cinco recargas de la misma persona, cada 30 minutos, y otra persona del expediente | Ninguna se rechaza por cantidad; pedir enseguida responde 409 «podrá pedir otra desde…»; la otra persona no espera | ✅ (2026-12-02) |
| R4b | Tusdatos informa caídas todas las fuentes pendientes | 409 «siguen caídas o en mantenimiento»; no se envía ni empieza la espera; en cuanto vuelve una, se puede pedir | ✅ (2026-12-02) |
| R4 | Consulta completa; usuario sin el permiso; acceso del otro tipo de contraparte | 409; 403; 404. Ninguna llamada a Tusdatos | ✅ |
| R5 | Consulta del sandbox después de pasar al servicio real | No se ofrece: «otro ambiente». Ninguna llamada | ✅ |
| R6 | Recargas hechas con versiones anteriores (sin `modo` ni `origen`) | Cuentan como recargas pedidas para la espera de 30 minutos, pero no limitan | ✅ (2026-12-02) |

En staging, con el sandbox, R1 se puede ver hasta el clic: la recarga termina como «Tusdatos no
admitió la recarga» (404). Para ver el botón habilitado hay que esperar 72 horas desde el cierre de
una consulta con fuentes pendientes (por ejemplo, la CC 113).

### Separación entre sandbox y servicio real

Estas pruebas cambian la configuración del sandbox al servicio real **sobre la misma base**. Solo
corren con respuestas grabadas: el servicio real exige contrato y credenciales.

| # | Situación | Qué debe pasar | Local, respuestas grabadas (2026-11-30) |
|---|---|---|---|
| S1 | Consulta hecha en el sandbox; se pasa al servicio real; se pide el mismo documento | Consulta nueva, no se reutiliza la de prueba | ✅ |
| S2 | Al revés: consulta real y luego se vuelve al sandbox | Consulta nueva | ✅ |
| S3 | Consulta de grupo después del cambio | No reutiliza la del otro ambiente | ✅ |
| S4 | Consulta admitida en el sandbox y todavía sin enviar cuando cambia el ambiente | Fallida, `AMBIENTE_PROVEEDOR_CAMBIADO`, sin llamar al servicio real | ✅ Sin ninguna llamada |
| S5 | Consulta ya enviada al sandbox, esperando resultado, cuando cambia el ambiente | Indeterminada, `AMBIENTE_PROVEEDOR_CAMBIADO`, sin preguntar su `jobid` al servicio real | ✅ Sin ninguna llamada |
| S6 | Consulta del sandbox cerrada sin PDF; se pasa al servicio real | La recuperación automática no pide al servicio real el PDF ni las capturas | ✅ Ninguna llamada en 4 h simuladas |
| S7 | Historial y detalle con consultas de los dos ambientes | Cada una muestra su ambiente; la marca de prueba no depende de la configuración actual | ✅ |
| S8 | Constancia del sandbox y del servicio real | La del sandbox dice «CONSULTA DE PRUEBA»; la real, «Servicio real» y sin ese aviso | ✅ |

**Portal (render local del componente):** consulta `sandbox` → aviso «CONSULTA DE PRUEBA» y fila
«Ambiente de Tusdatos: Pruebas (sandbox)»; consulta `produccion` → fila «Servicio real» y sin
aviso; consulta sin el dato → ni aviso ni fila. ✅

<a id="staging"></a>
## Staging

Staging tiene `1aa4f89` desde el 2026-12-02 y **no tiene datos**: las consultas de prueba se
borraron el 2026-12-04 ([P21](../produccion/PENDIENTES_PRODUCCION.md#p21)). Cualquier prueba
nueva empieza desde un expediente nuevo.

**Probado por el equipo en el portal el 2026-12-01, sin evidencia archivada:** E1, E2, E3, E7, E8
y E9, con lo esperado en la tabla de escenarios. Esa misma prueba encontró que el mismo NIT con y
sin dígito de verificación lanzaba dos consultas; se corrigió ese día (E4).

**Sigue pendiente de validar en el portal de staging**, con la versión actual:

- E4 (NIT con dígito de verificación, y después sin él en el mismo expediente), con la corrección
  del 2026-12-01.
- E5 y E6, con el «Historial de eventos» de las consultas indeterminadas, que se desplegó después
  de esa prueba.
- E10, E11 y E12 (reutilización, consulta de grupo y constancia).
- Las reglas de recarga del 2026-12-02: el botón deshabilitado antes de la hora 72 (R0) y, pasada
  la hora 72, el clic (R1), que en el sandbox termina en «Tusdatos no admitió la recarga».

Hace falta un usuario de Keycloak de staging con `acceso_clientes` o `acceso_proveedores`.

<a id="produccion"></a>
## Producción

**No ejecutada.** Producción no tiene ninguna consulta de listas: en la release del 2026-12-03 no se
hicieron consultas a propósito, y la base se limpió el 2026-12-04. Ya tiene la separación entre
sandbox y servicio real, así que una consulta de prueba quedaría marcada como tal.

Para ejecutarla hace falta:

1. **Autorización** para escribir datos de prueba en producción. Cada consulta queda guardada y no
   se puede borrar desde la aplicación; solo con una limpieza como la de
   [P21](../produccion/PENDIENTES_PRODUCCION.md#p21).
2. Un usuario de Keycloak de producción con `acceso_clientes` o `acceso_proveedores`, y un
   expediente de prueba.

Recorrido propuesto, con los mismos datos de la tabla de escenarios:

| Paso | Acción | Comprobar |
|---|---|---|
| P1 | Abrir un expediente de prueba → «Verificar SAGRILAFT» | Aviso «Tusdatos está en modo de pruebas (sandbox)» |
| P2 | E1 (CC 111) | Resultado con candidatos, capturas, marca «PRUEBA (sandbox)» en el historial, constancia con «CONSULTA DE PRUEBA» |
| P3 | E2 (CC 112) y repetirlo (E10) | Sin candidatos; el segundo intento dice que se reutilizó |
| P4 | E5 (CE) | Mensaje de reporte no entregado e «Historial de eventos» |
| P5 | Registrar una revisión sobre un registro de E1 | La revisión aparece en el historial de la consulta |
| P6 | Descargar una captura y la constancia | Cada descarga queda registrada (`EVIDENCIA_LEIDA`) |
| P7 | Revisar `/health` | Sin errores. En la cuenta anterior, con `PS-SAGRILAFT-Deploy` (perfil `sagrilaft-vieja`), el equipo lee los registros del trabajador en CloudWatch Logs (`/sagrilaft/staging/*` y `/sagrilaft/prod/*`) ([permisos](../produccion/configuracion/MATRIZ_AWS_CONFIG.md#qué-puede-hacer-hoy-el-rol-del-equipo)) |

## Lo que solo se puede probar con el servicio real

Requiere contrato y credenciales ([P15](../produccion/PENDIENTES_PRODUCCION.md#p15)). Cada
consulta gasta un crédito.

- Que llegue el PDF oficial (`report_pdf` / `report_nit_pdf`).
- La recarga gratuita (`/api/retry`), que en el sandbox responde 404, y por lo tanto el caso exitoso
  de «Reintentar fuentes pendientes».
- El historial (`/api/v1/checks`) para la CC en caché de 6 horas.
- Los códigos de `sources/status` de las fuentes de listas, el saldo (`/api/plans`) y la métrica
  `TusdatosCreditosRestantes`.
- La regla de PEP por función pública y el aviso de documento no validado con datos reales.
- Que la consulta funcione con API Token, o con usuario y clave si Tusdatos no habilita tokens.
- La recarga automática de fuentes indisponibles (Cumplimiento 360) en consultas por API: que una
  fuente pendiente se complete días después en el mismo reporte y aparezca la actualización
  «actualizada por Tusdatos». El sandbox tiene un reporte fijo y no la muestra.
