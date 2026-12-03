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

Última ejecución: **2026-12-01**, rama `feature/tusdatos-recargas-y-cidob` (sin commit), sobre
`dev` (`771634c`): CIDOB vuelve a las consultas, sin recarga durante la consulta, recargas los
y botón «Reintentar fuentes pendientes» desde la hora 72; desde el 2026-12-02, sin recargas automáticas, sin máximo y con 30 minutos entre recargas de la misma persona.

## Niveles de prueba

| Nivel | Qué cubre | Qué no cubre | Cómo se corre |
|---|---|---|---|
| Local, respuestas grabadas | API con JWT firmado → admisión → trabajador → resultado, historial, evidencias y constancia, sobre PostgreSQL desechable. Tusdatos simulado con respuestas grabadas del sandbox | La red y el portal en un navegador | `scripts/validacion/probar_listas_postgres.py … --seleccion test_externo_tusdatos` |
| Local, sandbox real | El mismo recorrido, pero cada llamada va al sandbox público de Tusdatos (`docs.tusdatos.co` y `static.tusdatos.co`) | El portal en un navegador | `… --tusdatos-sandbox-vivo --seleccion sandbox_vivo`. Deja `e2e_sandbox_vivo.jsonl` con la entrada, lo esperado y lo obtenido de cada escenario |
| Portal local | Que la pantalla muestre la marca de prueba y el ambiente | Datos de una consulta real | Render del componente con React en el servidor (no hay pruebas propias del portal: [P19](../produccion/PENDIENTES_PRODUCCION.md#p19)) |
| Staging | Lo desplegado, con el sandbox | La versión de esta rama (no desplegada) | Portal de staging con un usuario de Keycloak; registros del trabajador |
| Producción | Lo desplegado, con el sandbox | — | Portal de producción; **no ejecutada** (ver [Producción](#produccion)) |

## Escenarios

Expediente de prueba: persona jurídica, NIT 900000152, representante con CC 111. Los documentos
son los de prueba que publica Tusdatos; el sandbox no tiene datos de nadie real.

| # | Datos | Acción | Qué debe mostrar el sistema | Local, sandbox real (2026-12-01) |
|---|---|---|---|---|
| E1 | CC 111, expedición 2014-12-01 | «Generar reporte» | Completada, «Candidatos para revisión humana», registros en 12 fuentes (con CIDOB), capturas, constancia, **marca «PRUEBA (sandbox)»**, sin PDF oficial (el sandbox no lo entrega) | ✅ Completada, con candidatos en 12 fuentes y constancia. Ambiente `sandbox`. Sin PDF |
| E2 | CC 112 | «Generar reporte» | Completada, «Sin candidatos en las fuentes consultadas», marca de prueba | ✅ Completada, sin candidatos, 6 capturas. Titular según Tusdatos: «MIGUEL FERNANDO PEREZ GOMEZ» |
| E3 | CC 113 | «Generar reporte» | No concluyente: fuentes no consultadas; **no** recarga durante la consulta; aviso que explica las 72 horas de Tusdatos y las recargas de los días 4, 5 y 6; botón «Reintentar fuentes pendientes» | ✅ Fallida, no concluyente, código `FUENTES_NO_CONSULTADAS`, 12 fuentes no consultadas, sin `/api/retry` |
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
| R1 | CC con todas las fuentes pendientes, desde la hora 72 | El detalle ofrece el botón y «van 0 de 3». Al pulsarlo: `/api/retry` sobre el mismo reporte, ningún `launch`, consulta enlazada a nombre de quien la pidió, aviso «Recarga pedida desde el portal…», historial «reintento pedido en el portal» | ✅ |
| R2 | Doble clic (misma clave) y otro clic mientras la recarga está en curso | La misma recarga; el segundo clic responde 409 «en curso» | ✅ |
| R3 | Cinco recargas de la misma persona, cada 30 minutos, y otra persona del expediente | Ninguna se rechaza por cantidad; pedir enseguida responde 409 «podrá pedir otra desde…»; la otra persona no espera | ✅ (2026-12-02) |
| R4b | Tusdatos informa caídas todas las fuentes pendientes | 409 «siguen caídas o en mantenimiento»; no se envía ni empieza la espera; en cuanto vuelve una, se puede pedir | ✅ (2026-12-02) |
| R4 | Consulta completa; usuario sin el permiso; acceso del otro tipo de contraparte | 409; 403; 404. Ninguna llamada a Tusdatos | ✅ |
| R5 | Consulta del sandbox después de pasar al servicio real | No se ofrece: «otro ambiente». Ninguna llamada | ✅ |
| R6 | Recargas de versiones anteriores (sin `modo` ni `origen`) | Cuentan dentro de las 3 | ✅ |

En staging, con el sandbox, R1 se puede ver hasta el clic: la recarga termina como «Tusdatos no
admitió la recarga» (404). Las consultas viejas de la CC 113 comparten el mismo reporte del
sandbox (`d9530d51…`), que ya tiene recargas de días anteriores: es posible que el botón aparezca
deshabilitado por el máximo de 3.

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

Con el código anterior a este cambio, las pruebas S1 a S8 fallan (comprobado el 2026-11-30): la
consulta del sandbox se reutilizaba como real y se enviaba al servicio real.

**Portal (render local del componente):** consulta `sandbox` → aviso «CONSULTA DE PRUEBA» y fila
«Ambiente de Tusdatos: Pruebas (sandbox)»; consulta `produccion` → fila «Servicio real» y sin
aviso; consulta sin el dato → ni aviso ni fila. ✅

<a id="staging"></a>
## Staging

**Lo que se ve en los registros** (versiones `191a1d5` a `4413c43`, del 25 al 30-nov). Son las
llamadas que hizo el trabajador a Tusdatos durante las pruebas manuales del equipo. Sirven para
saber hasta dónde llegó cada consulta, pero **no muestran lo que se vio en el portal**.

| Documento | Consultas | Lo que hizo Tusdatos | Conclusión |
|---|---:|---|---|
| CC 111 | 4 | Reporte entregado; capturas 200; PDF 400 | Llegaron a resultado (E1) |
| CC 112 | 2 | Reporte entregado | Llegaron a resultado (E2) |
| CC 113 | 2 | Reporte entregado con errores; las 3 recargas (`/api/retry`) respondieron 404 | La recarga gratuita **no funciona en el sandbox**; sin probar en el servicio real |
| NIT 900000152 | 3 | Reporte entregado; `report_nit_pdf` respondió 200 once veces, pero sin un PDF | El sistema lo descarta y lo vuelve a pedir hasta 3 veces (E4) |
| CE 960696 | 1 | `report_json` 400 | Con la versión desplegada se cierra con el código genérico; el mensaje claro (E5) está en `fix/tusdatos-mensaje-sin-reporte`, sin desplegar |
| Pasaporte 381310014 | 1 | `report_json` 400 | Igual que la CE |
| Sin identificar | 1 | `launch` 400 | Documento rechazado por Tusdatos; los registros no dicen cuál |

Otros datos de los registros:

- `report_pdf` respondió 400 en las 31 peticiones (CC): el sandbox nunca entrega el PDF oficial.
- La captura `ofac_nombre` responde 403 siempre.
- Hubo una recarga automática el 2026-11-25.
- Ningún `ERROR` en el backend de staging entre el 23 y el 30-nov.

**No ejecutado en staging (hace falta):**

- Repetir E1 a E12 en el portal y confirmar lo que se ve. Hace falta un usuario de Keycloak de
  staging con `acceso_clientes` o `acceso_proveedores`, que no está disponible para estas pruebas
  automatizadas.
- Probar la separación sandbox/real y la constancia v3. Hace falta desplegar esta rama en
  staging (requiere autorización).
- Leer la base de staging para cotejar estado y conclusión de las 14 consultas. ECS Exec funciona,
  pero la sesión no ve `DATABASE_URL`; leerla exige sacar la clave de Secrets Manager. No se hizo
  sin autorización.

<a id="produccion"></a>
## Producción

**No ejecutada.** Producción no tiene ninguna consulta de listas (registros del trabajador y
custodia vacía al 2026-11-30).

Para ejecutarla hace falta:

1. **Autorización** para escribir datos de prueba en producción. Cada consulta queda guardada,
   igual que en [P21](../produccion/PENDIENTES_PRODUCCION.md#p21), y no se puede borrar: los
   triggers de auditoría lo impiden.
2. Un usuario de Keycloak de producción con `acceso_clientes` o `acceso_proveedores`, y un
   expediente de prueba.
3. **Primero, desplegar la separación sandbox/real.** Las consultas que se hagan antes también
   quedan marcadas en la base, porque el ambiente se guarda desde el 2026-11-12. Pero la versión
   desplegada hoy no muestra la marca en el portal ni en la constancia, y reutilizaría esas
   consultas al pasar al servicio real.

Recorrido propuesto, con los mismos datos de la tabla de escenarios:

| Paso | Acción | Comprobar |
|---|---|---|
| P1 | Abrir un expediente de prueba → «Verificar SAGRILAFT» | Aviso «Tusdatos está en modo de pruebas (sandbox)» |
| P2 | E1 (CC 111) | Resultado con candidatos, capturas, marca «PRUEBA (sandbox)» en el historial, constancia con «CONSULTA DE PRUEBA» |
| P3 | E2 (CC 112) y repetirlo (E10) | Sin candidatos; el segundo intento dice que se reutilizó |
| P4 | E5 (CE) | Mensaje claro de reporte no entregado (si ya está desplegado `fix/tusdatos-mensaje-sin-reporte`) |
| P5 | Registrar una revisión sobre un registro de E1 | La revisión aparece en el historial de la consulta |
| P6 | Descargar una captura y la constancia | Cada descarga queda registrada (`EVIDENCIA_LEIDA`) |
| P7 | Revisar registros del trabajador y `/health` | Sin errores |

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
- Si la consulta acepta usuario y clave (Basic Auth) o exige API Token.
- La recarga automática de fuentes indisponibles (Cumplimiento 360) en consultas por API: que una
  fuente pendiente se complete días después en el mismo reporte y aparezca la actualización
  «actualizada por Tusdatos». El sandbox tiene un reporte fijo y no la muestra.
