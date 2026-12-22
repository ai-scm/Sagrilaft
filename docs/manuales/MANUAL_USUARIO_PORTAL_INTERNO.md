# Manual de Usuario — Portal Interno SAGRILAFT

> Manual dirigido a los usuarios internos (Ventas/Capture, Legal, Finanzas, Recursos Humanos) que operan el Portal Interno para gestionar el proceso de vinculación SAGRILAFT de clientes y proveedores.

## Cómo usar este manual

Cada sección describe **una pantalla o un proceso** del portal: para qué sirve, cómo usarla paso a paso, qué pasa después de cada acción, y qué hacer si algo sale mal. No es necesario leerlo de corrido: puede ir directo a la sección que necesite desde el índice.

## Índice

1. [Introducción y acceso al portal](#1-introducción-y-acceso-al-portal)
2. [Crear acceso manual](#2-crear-acceso-manual)
3. [Accesos creados](#3-accesos-creados)
4. [Formularios recibidos](#4-formularios-recibidos)
5. [Documentos adjuntos y límites](#5-documentos-adjuntos-y-límites)
6. [Preguntas frecuentes y solución de problemas](#6-preguntas-frecuentes-y-solución-de-problemas)
7. [Firma electrónica y cierre del expediente](#7-firma-electrónica-y-cierre-del-expediente)

---

## 1. Introducción y acceso al portal

![Login del Portal Interno](./portal-interno/interno-01-login.png)

### 1.1 Qué es el Portal Interno

El **Portal Interno** es la herramienta que usan los equipos de Ventas/Capture, Legal, Finanzas y Recursos Humanos para gestionar el proceso de vinculación SAGRILAFT de clientes y proveedores: generar los accesos que se envían a la contraparte (cliente o proveedor), hacer seguimiento a esos accesos, y revisar/decidir sobre los formularios que la contraparte envía.

### 1.2 Cómo entrar

El portal exige iniciar sesión — no se puede navegar sin autenticarse. Al abrir la URL del portal, se le redirige automáticamente a la pantalla de inicio de sesión (Keycloak) antes de mostrar cualquier contenido.

- Si aparece un mensaje indicando que no fue posible conectar con el servicio de autenticación, comuníquese con el área de soporte técnico.
- Mientras utiliza el Portal Interno, el sistema mantiene su sesión activa automáticamente. Si por algún motivo la sesión finaliza, será redirigido a la pantalla de inicio de sesión. En ese caso, ingrese nuevamente sus credenciales para continuar utilizando el sistema.

### 1.3 Primer ingreso: configuración del autenticador móvil (OTP)

**La primera vez** que un usuario nuevo inicia sesión, Keycloak no lo deja entrar directo al portal: exige completar la configuración de la cuenta antes de mostrar cualquier pantalla del Portal Interno. Esto queda registrado del lado de Keycloak como "acciones requeridas" (típicamente **Configure OTP** y **Update Password**) y solo se pide una vez, al activar la cuenta.

**Configuración del autenticador móvil (Mobile Authenticator Setup):**

> ⚠️ *"You need to set up Mobile Authenticator to activate your account."*

1. **Instale una aplicación autenticadora** en su celular — cualquiera de estas tres: **FreeOTP**, **Microsoft Authenticator** o **Google Authenticator**.
2. **Escanee el código QR** que aparece en pantalla con la app ya instalada. Si no puede escanearlo, use el enlace **"Unable to scan?"** para obtener un método alternativo de configuración (una clave para ingresar manualmente en la app).
3. **Complete la configuración**: escriba el código de un solo uso (*One-time code*) que le genera la app, y asígnele un **Device Name** (nombre del dispositivo, útil si más adelante configura varios). Deje o quite la casilla **"Sign out from other devices"** según lo necesite, y confirme con el botón **Submit**.

Solo después de completar este paso (y cualquier otra acción requerida que Keycloak le solicite, como definir su contraseña) aparece la navegación normal del Portal Interno descrita en la sección [1.4](#14-navegación).

> ⚠️ **Guarde bien el acceso a su autenticador móvil.** En cada inicio de sesión posterior, Keycloak le pedirá el código de un solo uso generado por esa app, además de su contraseña. Si cambia de celular o pierde la app, no podrá iniciar sesión sin que el administrador de Keycloak le reconfigure el OTP desde la consola de administración.

### 1.4 Navegación

Una vez dentro, en la parte superior siempre ve la marca **"Portal Interno"** y cuatro pestañas:

| Pestaña | Lo lleva a |
|---|---|
| **Crear acceso** | [Crear acceso manual](#2-crear-acceso-manual) |
| **Ver accesos** | [Accesos creados](#3-accesos-creados) |
| **Formularios** | [Formularios recibidos](#4-formularios-recibidos) |
| **Verificar SAGRILAFT** | [Consultas en listas cautelares](#76-verificar-sagrilaft-consultas-en-listas-cautelares) |

Al entrar al portal, por defecto cae en **Crear acceso manual**. El título y la descripción de cada pantalla cambian según la pestaña activa (por ejemplo, en "Ver accesos" el subtítulo dice *"Consulte el estado de todos los accesos manuales generados."*).

### 1.5 Su usuario y cerrar sesión

En la esquina superior derecha, en una barra oscura visible en todas las pantallas, aparece su correo (o su usuario, si no tiene correo registrado) y el botón **"Cerrar sesión"**.

### 1.6 Qué ve cada usuario

El portal **no distingue un rol "administrador"**: todos los usuarios internos tienen acceso a las mismas pantallas y pueden ejecutar las mismas acciones (crear accesos, aprobar, rechazar, devolver, cargar documentos manualmente). La única diferencia real entre usuarios es el **tipo de contraparte** asignado a su usuario. Lo mismo aplica a la consulta en listas cautelares (ver [7.6](#76-verificar-sagrilaft-consultas-en-listas-cautelares)):

- Con rol para **Clientes**: solo ve y opera expedientes/accesos de tipo Cliente.
- Con rol para **Proveedores**: solo ve y opera expedientes/accesos de tipo Proveedor.
- Con ambos roles: ve y opera ambos tipos.

Los roles técnicos en Keycloak son `acceso_clientes` y `acceso_proveedores`.
Si su usuario no tiene ninguno de los dos roles asignados, el backend rechaza las
consultas con "Acceso denegado", pero la pantalla no muestra ese texto: aparece el
mensaje de error "No se pudieron cargar los accesos/formularios. Intente nuevamente."
en lugar de una lista vacía. Si esto le ocurre y no debería ser así, contacte a quien
administra los roles del portal.

### 1.7 Cosas importantes a tener en cuenta

- No existe una versión "de solo lectura" ni un rol con menos permisos que otro: quien tiene acceso a un tipo de contraparte, tiene control total sobre esos expedientes.
- La contraparte (cliente/proveedor) **nunca inicia sesión en este portal** — solo usa el enlace (sirve una sola vez) o el código+PIN que usted le genera desde [Crear acceso manual](#2-crear-acceso-manual).
- La configuración del autenticador móvil (sección [1.3](#13-primer-ingreso-configuración-del-autenticador-móvil-otp)) solo se pide la primera vez; en usos posteriores solo se le pedirá el código OTP junto con su contraseña.

---

## 2. Crear acceso manual

![Crear Acceso Manual](./portal-interno/interno-02-crear-acceso.png)

*Captura del 30 de septiembre de 2026: no muestra la pestaña **Verificar SAGRILAFT**, que se agregó después.*

### 2.1 Objetivo

Esta pantalla genera las credenciales que le permiten a un **cliente o proveedor** (la "contraparte") diligenciar el formulario SAGRILAFT desde fuera del portal. La contraparte no tiene usuario ni contraseña propios: usa el enlace o el código+PIN que usted genera aquí.

### 2.2 Cuándo usarla

Úsela cada vez que deba iniciar el proceso de vinculación de un cliente o proveedor nuevo, o cuando necesite reenviar credenciales porque el destinatario perdió el correo original.

### 2.3 Antes de empezar, tenga a mano

- Razón social completa de la empresa.
- Correo electrónico del representante legal (el correo con las credenciales llega ahí).
- Si el correo destinatario ya tiene un acceso activo, el sistema se lo advertirá — no necesita verificarlo antes.

### 2.4 Paso a paso

1. Ingrese a **Crear acceso manual** en el menú del portal.
2. Complete el formulario:

| Campo | Qué hacer |
|---|---|
| **Tipo de contraparte** | Seleccione **Cliente** o **Proveedor**. Determina qué tipo de expediente se crea. |
| **Área de Contacto** | Seleccione el área responsable de este trámite (Ventas/Capture, Legal, Finanzas, Recursos Humanos). |
| **Nombre o Razón social empresa** | Escriba el nombre completo de la empresa. |
| **Correo electrónico representante legal** | Escriba el correo donde llegarán las credenciales y, luego, las notificaciones del expediente. |

   Los campos marcados con asterisco rojo (**\***) son obligatorios. Si deja alguno vacío o el correo tiene un formato inválido, el sistema muestra el error debajo del campo correspondiente y no le permite continuar.

   Los campos **Código de petición** y **PIN de acceso** aparecen en gris con el texto "Se genera automáticamente": no se llenan a mano, el sistema los crea al confirmar.

3. Haga clic en **Crear acceso**.
4. Se abre una ventana de confirmación **"Confirmar creación del acceso"** con el resumen de lo que va a crear (correo, contraparte, razón social, área). Verifique los datos:
   - Si están correctos, haga clic en **Crear acceso** para confirmar.
   - Si necesita corregir algo, haga clic en **Editar datos** para volver al formulario.

### 2.5 Si ya existe un acceso activo para ese correo

El sistema no permite tener dos accesos activos al mismo tiempo para el mismo correo electrónico. Si intenta crear uno para un correo que ya tiene un acceso vigente, se abre la ventana **"Acceso activo existente"**:

> *"Ya existe un acceso activo para {correo}. ¿Desea reenviar las credenciales generando un nuevo PIN e invalidando el anterior?"*

- **Sí, reenviar y generar nuevo PIN**
- **Cancelar**: no hace ningún cambio.

**Qué pasa exactamente al confirmar el reenvío** (para no llevarse sorpresas):

- **No se crea un acceso nuevo ni un código de petición nuevo.** Es el mismo acceso: se le asigna un **PIN nuevo** y un **enlace nuevo**, manteniendo el mismo código de petición.
- El PIN y el enlace anteriores quedan **invalidados de inmediato** al confirmar — si el destinatario tenía el correo viejo abierto e intenta usar ese PIN, ya no le va a funcionar. Si tenía el formulario abierto en ese momento, su sesión se cierra y tiene que volver a entrar con el PIN nuevo (lo que guardó no se pierde).
- La **vigencia no se extiende**: la fecha "Válido hasta" sigue siendo la del acceso original (15 días hábiles desde su primera creación), no se reinicia por reenviar. Si el acceso original está por vencerse, reenviar no le da más plazo — hay que esperar a que expire y crear uno completamente nuevo.
- Se envía automáticamente un correo nuevo al mismo destinatario, con el mismo formato y asunto que el correo original ("SAGRILAFT — Credenciales de acceso a su formulario"), ahora con el PIN nuevo. No hay que hacer nada adicional para que salga.

⚠️ Solo puede solicitar un reenvío para el mismo correo cada 2 minutos. Si lo intenta antes, el sistema le indicará cuántos segundos le faltan — ver por qué en [2.9](#29-por-qué-el-sistema-limita-los-reenvíos-a-uno-cada-2-minutos).

### 2.6 Qué pasa después de crear el acceso

La pantalla muestra un panel de éxito **"Acceso manual generado exitosamente"** con:

- **Código de petición** y **PIN de acceso** — la contraparte los necesita para volver a entrar al formulario: el enlace sirve una sola vez, y después se entra con código y PIN. Comparta los tres solo con la contraparte.
- **Destinatario** y **Válido hasta** (fecha límite del acceso).
- El **enlace de diligenciamiento**, con un botón **Copiar enlace** para compartirlo fácilmente. **No lo abra usted para probarlo:** el enlace sirve una sola vez, y si usted lo abre, la contraparte ya no podrá usarlo (tendrá que entrar con código y PIN).
- Dos botones para continuar: **Ver todos los accesos** (va a la pantalla de [Accesos creados](#3-accesos-creados)) o **Crear otro acceso** (limpia el formulario para un nuevo registro).

> **Nota de seguridad importante:** el PIN se muestra **una sola vez** en esta pantalla. Anótelo o compártalo de forma segura antes de salir, especialmente si el correo automático no le llega al representante legal.
>
> Después de creado, tiene una ventana de **10 minutos** para volver a consultarlo desde "Accesos creados" — pero **solo funciona en el mismo navegador y la misma sesión donde lo creó** (la ventana de gracia se guarda localmente en su navegador, no en el servidor). Si cierra la pestaña, usa otro computador, o un compañero abre "Accesos creados" para revisar el mismo acceso, **no podrá ver el PIN aunque estén dentro de los 10 minutos**. Pasada la ventana — o desde cualquier otro navegador — el sistema muestra "Ventana de gracia concluida" y el PIN queda descartado: la única opción es generar un reenvío (ver [2.5](#25-si-ya-existe-un-acceso-activo-para-ese-correo)).

El correo con las credenciales se envía automáticamente al destinatario; no es necesario reenviarlo manualmente salvo que no llegue.

> **Hay dos formas de que la contraparte reciba sus credenciales — una automática y una manual, y ambas están disponibles siempre que crea un acceso:**
> 1. **Automática:** el correo con el código, el PIN y el enlace se envía solo, al correo del representante legal.
> 2. **Manual (respaldo):** si el correo no llega, usted mismo tiene el código, PIN y enlace **en esta misma pantalla** justo después de crear el acceso — cópielos o compártalos por otro medio (WhatsApp, llamada, etc.). Si ya salió de esta pantalla, todavía puede recuperarlos yendo a **Ver accesos** y haciendo clic en la tarjeta del acceso que acaba de crear, pero solo dentro de los primeros **10 minutos** y desde el mismo navegador (ver [3.5](#35-al-hacer-clic-en-una-tarjeta)). Pasada esa ventana, la única opción es generar un reenvío (sección [2.5](#25-si-ya-existe-un-acceso-activo-para-ese-correo)).

### 2.7 Errores comunes en esta pantalla

| Situación | Qué significa | Qué hacer |
|---|---|---|
| "Seleccione el tipo de contraparte" / "Seleccione el área de contacto" / "Ingrese la razón social" / "Ingrese el correo electrónico" | Falta un campo obligatorio | Complete el campo indicado |
| "Ingrese un correo electrónico válido" | El correo no tiene un formato válido (ej. falta el `@` o el dominio) | Revise que el correo esté bien escrito |
| "Ya existe un acceso activo para este correo electrónico" | Ya se generó un acceso vigente para ese destinatario | Use la opción de reenvío (ver [2.5](#25-si-ya-existe-un-acceso-activo-para-ese-correo)) en vez de crear uno nuevo |
| "Demasiadas solicitudes. Debe esperar *N* segundos..." | Se solicitó un reenvío para el mismo correo antes de que pasaran 2 minutos desde el último envío (ver [2.9](#29-por-qué-el-sistema-limita-los-reenvíos-a-uno-cada-2-minutos)) | Espere el tiempo indicado y vuelva a intentar |
| "Error al crear el acceso. Verifique los datos e intente nuevamente." | Error genérico (ej. problema de conexión) | Revise los datos y reintente; si persiste, repórtelo al área técnica |

### 2.8 Cosas importantes a tener en cuenta

- El acceso generado **vence en 15 días hábiles** desde su creación. Si el cliente/proveedor no lo usa a tiempo, debe generarse uno nuevo (o reenviarse, ver [2.5](#25-si-ya-existe-un-acceso-activo-para-ese-correo)).
- Un acceso solo puede usarse **una vez para enviar el formulario completo**: al enviarlo, queda "consumido" y no se puede reutilizar. La excepción es la devolución para corrección (sección [4.5.3](#453-devolver-para-corrección)) y la reapertura de un expediente cerrado (sección [7.9](#79-reabrir-actualización)): en esos casos el sistema genera un enlace nuevo con una vigencia nueva de 15 días hábiles.
- El sistema no distingue entre roles internos "administrador" y "usuario normal" — cualquier persona con acceso al portal para el tipo de contraparte correspondiente (cliente o proveedor) puede crear accesos manuales.
- Reenviar **no reinicia el reloj de vigencia** — ver [2.5](#25-si-ya-existe-un-acceso-activo-para-ese-correo).

### 2.9 Por qué el sistema limita los reenvíos a uno cada 2 minutos

Si intenta crear o reenviar un acceso para un correo que ya tiene uno activo, y lo hace antes de que pasen 2 minutos desde el último envío, el sistema responde:

> *"Demasiadas solicitudes. Debe esperar N segundos antes de solicitar otro acceso para este correo."*

**Por qué existe esta espera:** cada vez que se reenvía, el PIN anterior queda invalidado de inmediato y se dispara un correo nuevo (ver [2.5](#25-si-ya-existe-un-acceso-activo-para-ese-correo)). Si no existiera este límite, hacer clic varias veces seguidas (por ejemplo, por impaciencia o doble clic accidental) generaría **varios correos con PINs distintos en pocos segundos**, todos menos el último ya inválidos — el destinatario terminaría confundido sobre cuál de los correos y cuál PIN es el vigente. La espera de 2 minutos evita ese bombardeo de correos contradictorios hacia la contraparte; no es una medida de seguridad contra ataques, es una protección de experiencia para quien recibe el correo.

Detalles útiles para explicarlo a la contraparte o a un compañero:
- La espera es **por correo electrónico**, no por su usuario ni por su computador — puede seguir creando accesos nuevos para otros correos sin ninguna espera; el límite solo aplica al mismo destinatario que ya tiene un acceso activo.
- El conteo de los 2 minutos empieza desde el último envío de correo para ese acceso (ya sea la creación original o el último reenvío), por eso a veces el mensaje indica menos de 120 segundos restantes: es lo que falta desde el último envío, no un contador que reinicia desde cero cada vez que usted lo intenta.

---

## 3. Accesos creados

![Listado de Accesos Creados](./portal-interno/interno-03-lista-accesos.png)

*Captura del 30 de septiembre de 2026: no muestra la pestaña **Verificar SAGRILAFT**, que se agregó después.*

### 3.1 Objetivo

Esta pantalla lista todos los accesos manuales generados desde [Crear acceso manual](#2-crear-acceso-manual), para que pueda consultar su estado, filtrarlos y — dentro de una ventana muy corta — volver a ver las credenciales de uno recién creado.

### 3.2 Cuándo usarla

- Para verificar si un cliente/proveedor ya diligenció el formulario o si su acceso sigue pendiente.
- Para saber si un acceso venció y hay que generar uno nuevo.
- Para recuperar las credenciales que acaba de crear, si olvidó copiarlas (solo funciona unos minutos -> 10, ver [3.5](#35-al-hacer-clic-en-una-tarjeta)).

### 3.3 Qué muestra la pantalla

En la parte superior:
- Un contador de resultados (ej. *"12 accesos creados"* o, si hay filtros activos, *"3 de 12 accesos"*).
- Botón **Actualizar** (mientras carga, muestra "Cargando…") para refrescar la lista sin recargar la página.

> ⚠️ **Importante:** esta pantalla **no se actualiza sola**. La lista se carga una vez al entrar y se queda tal cual la vio, aunque el destinatario diligencie el formulario o un acceso expire mientras usted la tiene abierta. Si necesita ver el estado real en este momento (por ejemplo, para confirmar si ya se consumió un acceso), haga clic en **Actualizar** antes de decidir algo — no confíe en lo que ya llevaba un rato viendo en pantalla.

Barra de filtros (se pueden combinar entre sí, se aplican sobre la lista ya cargada):

| Filtro | Opciones |
|---|---|
| Buscador de texto | placeholder "Buscar por razón social o código…" — busca por razón social o código de petición |
| **Todos los estados** | Todos los estados / Activo / Consumido / Expirado |
| **Todas las áreas** | Todas las áreas / Ventas/Capture / Legal / Finanzas / Recursos Humanos |
| **Todos los tipos** | Todos los tipos / Cliente / Proveedor |

Si hay algún filtro aplicado, aparece el botón **Limpiar filtros** para restablecerlos todos de una vez.

### 3.4 Cómo leer cada tarjeta

Cada acceso se muestra como una tarjeta con:

- **Código de petición** y **Razón social** de la empresa.
- Una etiqueta de estado (badge) en la esquina superior derecha:
  - 🟢 **Activo** — el enlace sigue vigente y el formulario todavía es editable por el destinatario. Un formulario que ya fue enviado pero devuelto para corrección (En corrección) también aparece como Activo, porque el destinatario vuelve a diligenciarlo.
  - 🔵 **Consumido** — el destinatario ya envió el formulario; el acceso no se puede volver a usar.
  - 🔴 **Expirado** — se venció el plazo de 15 días hábiles sin que se completara el formulario. La tarjeta además se resalta con borde y fondo rojizo para distinguirla de un vistazo.
- Chip con el **tipo de contraparte** (Cliente/Proveedor) y chip con el **área responsable**.
- Chip con el **correo destinatario**, o si aún no se registró ninguno, el chip **"⏳ Pendiente de correo"**.
- Una fecha, cuyo texto cambia según el estado:
  - Consumido → *"Enviado el {fecha}"* (o solo "Enviado" si no hay fecha registrada).
  - Expirado → *"Venció el {fecha}"* (en rojo).
  - Activo → *"Vence el {fecha}"*.

Si hay más de 5 accesos que coincidan con los filtros, aparecen controles de paginación al final de la lista.

**Mensajes cuando no hay resultados:**
- *"No hay accesos creados aún."* — todavía no se ha creado ningún acceso.
- *"Ningún acceso coincide con los filtros seleccionados."* — hay accesos, pero ninguno cumple los filtros actuales (pruebe con "Limpiar filtros").

### 3.5 Al hacer clic en una tarjeta

El comportamiento depende de si **usted mismo, en este mismo navegador**, creó ese acceso hace menos de 10 minutos:

- **Dentro de la ventana de gracia (mismo navegador, ≤10 min desde su creación):** se abre el modal **"Credenciales del Acceso"** con el código de petición, el PIN, el destinatario (si existe), la fecha de vigencia y el enlace de diligenciamiento (con botón "Copiar enlace"). Incluye el aviso: *"Estás viendo estas credenciales porque fueron generadas recientemente (ventana de gracia). Una vez expirada esta ventana, el PIN no podrá recuperarse."*
- **Fuera de la ventana, en otro navegador, o para un acceso creado por otra persona:** se abre el modal **"Ventana de gracia concluida"**, indicando que las credenciales completas ya no están disponibles y que el PIN fue descartado por seguridad. La única salida es generar un nuevo acceso (o un reenvío, ver [2.5](#25-si-ya-existe-un-acceso-activo-para-ese-correo)) si el destinatario todavía necesita el enlace.

> ⚠️ **Importante:** esta pantalla **nunca** es un lugar para recuperar el PIN de un acceso creado por otro compañero o en otra sesión, ni siquiera dentro de los primeros 10 minutos. La ventana de gracia se guarda únicamente en el navegador que generó el acceso. Si necesita compartir credenciales con otra persona del equipo, cópielas desde la pantalla de éxito al momento de crearlas (sección [2.6](#26-qué-pasa-después-de-crear-el-acceso)).

### 3.6 Errores comunes en esta pantalla

| Situación | Qué significa | Qué hacer |
|---|---|---|
| "No se pudieron cargar los accesos. Intente nuevamente." | Falló la carga de la lista (ej. problema de red o del servidor) | Haga clic en **Actualizar**; si persiste, repórtelo al área técnica |
| La tarjeta no me deja ver el PIN aunque acabo de crearlo | Puede estar en otro navegador/pestaña distinto al que usó para crearlo, o ya pasaron más de 10 minutos | Genere un reenvío desde [Crear acceso manual](#2-crear-acceso-manual) si aún necesita compartir el enlace |
| Un acceso sigue en "Activo" pero el destinatario dice que ya envió el formulario | Puede que el formulario aún no haya llegado a "Formularios recibidos" por un error de envío | Verifique en [Formularios recibidos](#4-formularios-recibidos); si no aparece, pida al destinatario reintentar el envío o enviar el error antes de generar un acceso nuevo |

---

## 4. Formularios recibidos

![Formularios Recibidos](./portal-interno/interno-04-formularios.png)

*Captura del 30 de septiembre de 2026: no muestra la pestaña **Verificar SAGRILAFT** ni el chip con el correo del representante legal, que se agregaron después.*

### 4.1 Objetivo

Aquí revisa los formularios SAGRILAFT que las contrapartes (clientes/proveedores) diligenciaron y enviaron a través del enlace generado en [Crear acceso manual](#2-crear-acceso-manual), y decide si el formulario queda **aprobado**, se **rechaza**, o se **devuelve** para que el destinatario lo corrija.

### 4.2 Cuándo usarla

Revísela periódicamente para atender los formularios en estado **Enviado** — son los que tienen una decisión suya pendiente.

### 4.3 Vista de lista

En la parte superior:
- Contador de resultados (ej. *"12 formularios recibidos"*) y botón **Actualizar** / "Cargando…".

> ⚠️ **Importante:** al igual que en [Accesos creados](#33-qué-muestra-la-pantalla), esta lista **no se actualiza sola**: se carga una vez al entrar a la pestaña y no refleja cambios que ocurran después (un formulario que llega, una decisión que toma otro compañero, etc.) hasta que haga clic en **Actualizar**. Si va a revisar qué está pendiente, actualice primero.

- Dos tarjetas tipo "carpeta" — **Clientes** y **Proveedores**, cada una con su conteo — que funcionan como filtro rápido por tipo de contraparte (clic para activar/desactivar).

Filtros adicionales (se combinan entre sí):
- Buscador, placeholder **"Buscar por razón social o código…"**.
- Select **"Todos los tipos"** (Cliente/Proveedor).
- Select **"Todos los estados"**: Enviado, En corrección, Validado, Rechazado, Pendiente firma, Firmado, Cerrado.

Cada expediente se muestra como una tarjeta con: razón social (o *"(Sin razón social)"* si aún no se registró), código de petición, badge de estado, chip de tipo de contraparte, chip de NIT (si ya se identificó), chip con el correo del representante legal (el que se escribió al crear el acceso; si es muy largo se corta con «…» y el completo aparece al pasar el mouse), chip con la cantidad de documentos adjuntos, y la fecha de última actualización.

Mensajes cuando no hay resultados:
- *"Aún no hay formularios enviados. Aparecerán aquí cuando los destinatarios completen y envíen el formulario SAGRILAFT."*
- *"Ningún formulario coincide con los filtros seleccionados."*

Si hay múltiples páginas de resultados, aparecen controles de paginación (*"Mostrando X–Y de Z"*, *"Página A de B"*, **← Anterior** / **Siguiente →**).

Al hacer clic en una tarjeta se abre el **detalle del expediente** (sección 4.4) sobre la misma pantalla.

### 4.4 Vista de detalle del expediente

![Detalle del Expediente](./portal-interno/interno-05-detalle-expediente.png)

*Captura del 30 de septiembre de 2026: no muestra el correo del representante legal en el encabezado, que se agregó después.*

**Encabezado:** razón social, código de petición, badges de tipo de contraparte, tipo de solicitud y estado actual (y de causal de cierre, si el expediente ya está cerrado), la fecha de envío o de cierre, y el correo del representante legal. Botón **← Volver a formularios** para regresar a la lista.

> ⚠️ **Importante:** el detalle del expediente **no tiene un botón propio de "Actualizar"**. Se refresca solo cuando usted mismo ejecuta una acción dentro de él (Aprobar, Rechazar, Devolver, Enviar a firma, etc.). Si sospecha que el estado cambió por otra vía (por ejemplo, un compañero lo revisó desde otro equipo), la única forma de verlo actualizado es hacer clic en **← Volver a formularios**, luego **Actualizar** en la lista, y volver a abrir la tarjeta.

**Alertas** (cuando aplican):
- Aviso de reapertura: aparece solo cuando el expediente se reabrió y no se pudo enviar el correo al destinatario. Desaparece al recargar la pantalla.
- Error de certificado, si aplica.

El detalle del expediente ya no muestra resultados de listas cautelares: las consultas se hacen desde la pestaña **Verificar SAGRILAFT** (ver [7.6](#76-verificar-sagrilaft-consultas-en-listas-cautelares)).

**Resumen del Expediente:** muestra el Formulario Oficial SAGRILAFT y, si ya existe, el Reporte Final de Cierre con su botón de descarga.

**Historial de versiones del formulario:** cada vez que la contraparte envía (o reenvía tras una corrección) se genera una versión nueva del formulario en PDF (v1, v2…). Aquí aparecen todas, con su fecha y tamaño; la más reciente lleva la marca **Versión activa**. Cada una se puede descargar.

El detalle de documentos adjuntos se documenta en la [sección 5](#5-documentos-adjuntos-y-límites).

Otros botones visibles en el encabezado según el estado del expediente — **Reabrir Actualización**, **Cargar Formulario Manual**, **Cerrar Expediente** — pertenecen a procesos posteriores (cierre, carga manual) que se documentan en la [sección 7](#7-firma-electrónica-y-cierre-del-expediente); no forman parte de la revisión inicial de esta sección.

### 4.5 Revisar y decidir: Aprobar, Rechazar o Devolver

![Botones de Revisión](./portal-interno/interno-06-botones-revision.png)

Estas tres acciones **solo están disponibles mientras el expediente está en estado "Enviado"**. En ese estado, el detalle muestra el banner:

> **Formulario recibido — pendiente de revisión**
> Revise los documentos adjuntos y apruebe, rechace o devuelva el formulario.

Con tres botones: **Aprobar**, **Rechazar**, **Devolver**.

#### 4.5.1 Aprobar

1. Haga clic en **Aprobar**.
2. Se abre la confirmación **"¿Aprobar formulario?"**: *"El expediente pasará a estado Validado y quedará listo para enviarse a firma electrónica. ¿Desea continuar?"*
3. Confirme con **Sí, aprobar** (o **Cancelar** para no hacer nada).

No pide ningún motivo ni comentario. Al confirmar, el expediente pasa a **Validado** y el banner cambia a "listo para firma electrónica". Si algo falla, el mensaje de error reemplaza el subtítulo del banner.

> **¿Qué pasa realmente si aprueba por error?** Tranquilo: **Aprobar solo cambia el estado interno del expediente a "Validado"**, nada más. No envía nada a firma, no contacta a ZohoSign, ni le llega ninguna notificación a la contraparte para firmar — eso solo ocurre cuando, ya en estado Validado, alguien hace clic aparte en el botón **Enviar a firma** (ver [7.2](#72-estado-validado--enviar-a-firma)). Es decir, entre Aprobar y Enviar a firma hay un paso intermedio y deliberado: aprobar por sí solo no dispara el proceso de firma electrónica.
> Por eso, mientras el expediente siga en **Validado** y todavía no se haya hecho clic en "Enviar a firma", **Deshacer aprobación** lo regresa a "Enviado" (aparece en el mismo lugar donde antes estaba el botón Aprobar) sin ninguna consecuencia externa — es como si nunca lo hubiera aprobado. Si ya alcanzó a hacer clic en "Enviar a firma" antes de darse cuenta del error, el expediente pasó a **Pendiente firma** y ya no aplica "Deshacer aprobación": ahí la forma de revertirlo es **Cancelar firma** (sección [7.3](#73-estado-pendiente-firma--verificar-o-cancelar)), que sí notifica a la contraparte porque la solicitud ya salió hacia ZohoSign.

#### 4.5.2 Rechazar

1. Haga clic en **Rechazar**.
2. Se abre el formulario **"Rechazar formulario"** con dos campos:

| Campo | Obligatorio | Detalle |
|---|---|---|
| **Motivo del rechazo** | Sí | Mínimo 20 caracteres, máximo 1000. *"Uso interno — queda en la auditoría del expediente. No se envía al destinatario."* El botón de confirmar permanece deshabilitado hasta cumplir el mínimo. |
| **Mensaje para el destinatario** | No | Si lo llena, mínimo 10 caracteres, máximo 500. Este sí lo recibe la contraparte. |

   El modal advierte: *"Esta acción es definitiva. El formulario pasará a estado **Rechazado** y no podrá retomarse sin crear un nuevo link de diligenciamiento."*

3. Haga clic en **Confirmar rechazo**.
4. Aparece una segunda confirmación, **"¿Confirmar rechazo?"**: *"El formulario será rechazado definitivamente y no podrá retomarse. ¿Desea continuar?"* — confirme con **Sí, rechazar**.

Al confirmar, el expediente queda en **Rechazado**. La contraparte solo recibe un correo si escribió el **"Mensaje para el destinatario"**; sin ese mensaje no se envía ninguna notificación, aunque el motivo interno sí queda en la auditoría. **No hay un botón para deshacer un rechazo.** Si la contraparte debe volver a intentarlo, hay que generar un nuevo acceso manual. Vea también la advertencia de la sección [4.8](#48-cosas-importantes-a-tener-en-cuenta) sobre la carga manual de un expediente rechazado.

#### 4.5.3 Devolver (para corrección)

1. Haga clic en **Devolver**.
2. Se abre el formulario **"Devolver formulario para corrección"**: *"El destinatario recibirá un correo con las especificaciones indicadas y podrá acceder al formulario para corregir o completar la información solicitada."*
3. Escriba las **especificaciones de corrección** (obligatorio, mínimo 20 caracteres — el modal muestra cuántos caracteres lleva y cuántos faltan). Es el texto que el destinatario va a leer, así que sea concreto: qué campo está mal y/o cómo debería corregirlo, no solo "hay errores en el formulario".
4. Opcionalmente, marque en **"Campos específicos que requieren corrección o actualización"** las casillas de los campos puntuales del formulario que debe revisar (agrupados por paso, ej. "Paso 2 — Información básica"; los grupos que ve dependen de si el expediente es persona natural o jurídica). El propio modal lo aclara: *"Opcional — selecciona los campos para que el destinatario los vea resaltados en el formulario."*
5. Haga clic en **Confirmar devolución**.
6. Aparece la confirmación **"¿Confirmar devolución?"**: *"El formulario será devuelto y se notificará al remitente para su corrección. ¿Desea continuar?"* — confirme con **Sí, devolver**.

Al confirmar, el expediente pasa a **En corrección**, se reactiva el acceso del destinatario con un enlace nuevo y una vigencia nueva de 15 días hábiles, y se le notifica por correo. El enlace nuevo también sirve una sola vez; después la contraparte entra con su código de petición y el PIN que ya tenía (la devolución no cambia el PIN). El banner cambia a "Formulario devuelto - en corrección".

> ⚠️ **El selector de campos (paso 4) es realmente opcional — el sistema no lo exige para confirmar la devolución.** El botón "Confirmar devolución" solo se activa por el mínimo de 20 caracteres en las especificaciones; puede dejar **todas las casillas sin marcar** y aun así devolver el formulario sin ningún bloqueo.
>
> Esto significa que, por ejemplo, si escribe "el RUT adjunto está vencido, por favor cargue uno vigente" en las especificaciones pero no marca ninguna casilla, la devolución se confirma igual (aunque no es lo recomendable). La diferencia está en lo que recibe el destinatario: el correo siempre incluye el texto de especificaciones, pero la lista puntual de "Campos que requieren corrección" **solo aparece en el correo si marcó al menos una casilla**. Sin casillas marcadas, el destinatario solo cuenta con su redacción libre para entender qué corregir, en vez de ver los campos exactos resaltados en el formulario — por eso, siempre que pueda, es preferible seleccionar los campos puntuales además de escribir las especificaciones.

> Mientras el expediente siga en **En corrección**, el botón Devolver es reemplazado por **Deshacer devolución**, que pide confirmación del navegador (*"¿Está seguro de que desea deshacer la devolución de este formulario?"*) antes de regresarlo a "Enviado".

### 4.6 Historial del expediente

Debajo del detalle está el **Historial del Expediente**: una línea de tiempo con **todos** los eventos ocurridos sobre ese expediente durante todo su ciclo de vida.
Cada fila muestra:

- Un ícono de color según el tipo de evento (ver tabla abajo).
- El **título** del evento (texto fijo según el tipo).
- Una **descripción**: *"Cambio de estado: {anterior} → {nuevo}"* si el evento cambió el estado del expediente, o *"Estado actualizado a {nuevo}"* si no había un estado anterior registrado. Esta descripción es genérica y aplica a cualquier tipo de evento, no solo a los de aprobación/rechazo.
- Si el evento es un cierre de expediente, un chip adicional **"Causal:"** con el texto de la causal elegida (ver [7.8](#78-cerrar-expediente)).
- Si quien hizo la acción escribió un comentario o justificación (al cerrar, reabrir o cargar un documento a mano), aparece debajo como **"Justificación:"**. Si es largo se muestra en dos líneas con **Ver más** para leerlo completo. El mismo texto sale completo en el reporte de auditoría (**Ver auditoría completa**).
- Quién lo hizo: **SISTEMA** (con ícono de reloj) si fue una acción automática, el usuario responsable (con ícono de persona), o **"Desconocido"** si no quedó registrado.
- La fecha y hora exacta.

**Todos los tipos de evento que puede ver** (línea de tiempo completa, no solo los de esta sección 4):

| Título mostrado | Color del ícono | Cuándo ocurre |
|---|---|---|
| "Formulario creado" | Morado (informativo) | Se generó el expediente (creación del acceso manual). *Nota: este evento no se registra actualmente en la línea de tiempo.* |
| "Formulario enviado" | Morado | La contraparte envió el formulario, o se reenvió tras una corrección |
| "Formulario aprobado" | Verde (éxito) | Sección [4.5.1](#451-aprobar) |
| "Formulario rechazado" | Rojo (alerta) | Sección [4.5.2](#452-rechazar) |
| "Formulario devuelto" | Rojo | Sección [4.5.3](#453-devolver-para-corrección) |
| "Devolución revertida" | Morado | Se usó "Deshacer devolución" |
| "Formulario cargado manual" | Azul (carga) | Sección [5.3](#53-documentos-que-carga-el-operador-interno-cargar-formulario-manual) |
| "Reporte final cargado" | Morado | Se cerró el expediente adjuntando el informe final (sección [7.8](#78-cerrar-expediente)) |
| "Reporte final eliminado" | Morado | Se eliminó un informe final previamente cargado. *Nota: este evento no se registra actualmente.* |
| "Expediente cerrado" | Verde | Sección [7.8](#78-cerrar-expediente) |
| "Expediente reabierto" | Morado | Se usó "Reabrir Actualización" (sección [7.9](#79-reabrir-actualización)) |
| "Firma iniciada" | Morado | Se hizo clic en "Enviar a firma" (sección [7.2](#72-estado-validado--enviar-a-firma)) |
| "Firma completada" | Verde | La contraparte firmó en ZohoSign (sección [7.4](#74-estado-firmado--descargar-o-reabrir-revisión)) |
| "Firma cancelada" | Rojo | Se usó "Cancelar firma" (sección [7.3](#73-estado-pendiente-firma--verificar-o-cancelar)) |
| "Documento cargado" | Azul | Se adjuntó un documento al expediente. *Nota: este evento no se registra actualmente.* |
| "Documento eliminado" | Morado | Se eliminó un documento adjunto. *Nota: este evento no se registra actualmente; eliminar un documento no deja rastro en la línea de tiempo.* |
| "Alerta de integridad" | Morado | Ver aviso especial abajo |

> ⚠️ **Sobre "Alerta de integridad":** este evento (internamente `CAMBIO_DIRECTO_BD`) no es una acción que alguien haga desde el portal — indica que un dato del expediente fue modificado **directamente en la base de datos**, sin pasar por ninguna de las acciones normales de la aplicación. Es una señal de auditoría, no un error suyo. Si ve uno de estos eventos y no tiene contexto de por qué ocurrió, repórtelo al área técnica/de cumplimiento en vez de ignorarlo.

Si aún no hay eventos: *"No hay eventos registrados."* 
Si falla la carga: *"No se pudo cargar el historial del expediente."*

**Botón "Ver auditoría completa":** descarga directamente un **PDF de cadena de custodia** (archivo `auditoria_{primeros 8 caracteres del ID}.pdf`). Ese PDF incluye la línea de tiempo completa de eventos, el listado de documentos del expediente con su huella digital (hash SHA-256) para verificar que no fueron alterados, y una firma HMAC del propio reporte para comprobar su integridad — es el documento que se usaría para sustentar el proceso ante una auditoría externa. Mientras se genera, el botón muestra "Descargando...". Si no se puede generar (por ejemplo, un problema con el motor de generación de PDF del servidor), verá un mensaje de error en rojo dentro de esta misma sección en vez de la descarga.

### 4.7 Errores comunes en esta pantalla

| Situación | Qué significa | Qué hacer |
|---|---|---|
| El botón "Confirmar rechazo" no se activa | El "Motivo del rechazo" tiene menos de 20 caracteres | Complete el motivo hasta llegar al mínimo indicado |
| El botón "Confirmar devolución" no se activa | Las especificaciones de corrección tienen menos de 20 caracteres | Amplíe la descripción de lo que debe corregir el destinatario |
| Mensaje de error dentro del banner al Aprobar/Rechazar/Devolver | Falló la llamada al servidor (ej. problema de red) | Reintente la acción; si persiste, repórtelo al área técnica |
| "No se pudo cargar el historial del expediente." | Falló la carga del historial | Recargue el detalle del expediente |
| Error al hacer clic en "Ver auditoría completa" | Falló la generación del PDF de cadena de custodia en el servidor | Reintente; si persiste, repórtelo al área técnica |
| Ya no veo los botones Aprobar/Rechazar/Devolver | El expediente ya no está en estado "Enviado" (ya fue decidido, o está en corrección/firma/cerrado) | Revise el estado actual en el badge del encabezado; use "Deshacer aprobación" o "Deshacer devolución" si necesita revertir |

### 4.8 Cosas importantes a tener en cuenta

- Las tres acciones (Aprobar, Rechazar, Devolver) **solo aparecen cuando el expediente está en estado "Enviado"**.
- **Rechazar no tiene opción de "deshacer"**. Aprobar y Devolver sí se pueden deshacer mientras el expediente no haya avanzado más (Validado → Deshacer aprobación; En corrección → Deshacer devolución).
- ⚠️ **Un expediente rechazado sí puede volver a Enviado** con el botón **Cargar Formulario Manual**, que el portal mantiene habilitado en estado Rechazado. Esa carga sube un PDF nuevo sin notificar a la contraparte. No use esa vía para revertir un rechazo sin revisarlo antes con el área responsable.
- En **Rechazar**, el "Motivo del rechazo" es de uso interno (queda en la auditoría) y **no llega al destinatario**. Si quiere que la contraparte reciba una explicación, escriba el campo opcional "Mensaje para el destinatario": sin él, la contraparte no recibe ningún correo.
- En **Devolver**, las especificaciones sí se envían al destinatario por correo junto con el enlace renovado para corregir el formulario.

---

## 5. Documentos adjuntos y límites

### 5.1 Objetivo

Aclarar qué documentos se cargan, desde dónde, y los **dos límites de tamaño distintos** que maneja el sistema según quién sube el archivo — un punto que genera confusión si no se explica bien.

### 5.2 Documentos que carga la contraparte (formulario público)

En el paso **"📄 Documentos Adjuntos"** del formulario, la contraparte debe subir
los seis documentos requeridos:

| Documento | Formatos aceptados | Indicación adicional |
|---|---|---|
| Cédula del Representante Legal | PDF, JPG, PNG | — |
| Certificado de Existencia y Representación Legal | PDF | No mayor a 30 días |
| Estados Financieros | PDF | — |
| Declaración de Renta | PDF | — |
| RUT (Registro Único Tributario) | PDF | Debe ser del año en curso |
| Certificado Bancario | PDF | — |

El formulario avisa: *"Cada documento se analiza con IA en el momento de carga. Los campos del formulario se completan solos. (Recuerda validar que todo esté correcto, la IA puede cometer errores)."* — es decir, algunos campos se autocompletan a partir del documento subido, pero deben revisarse igual.

La contraparte no puede continuar/radicar si falta alguno de estos documentos.
Si intenta enviar el formulario incompleto, el sistema indica exactamente cuales
documentos faltan. Ese rechazo no consume el acceso, no genera PDF oficial, no
crea auditoria y no emite alerta al portal interno; el destinatario puede subir
los faltantes y volver a enviar.

**Límite de tamaño:** 15 MB por archivo (configurable en el servidor). Si un archivo supera el límite, el formulario público ahora le muestra al destinatario el motivo exacto justo debajo del campo correspondiente, en rojo: *"El archivo supera el límite permitido de 15 MB."* — con el valor de MB siempre igual al configurado en el servidor, para que nunca quede desactualizado en el mensaje. El mensaje desaparece automáticamente en cuanto la contraparte intenta subir un archivo nuevo para ese mismo documento.

> **Nota para quien dé soporte:** el backend valida catálogo documental, extensión,
> `content_type` y tamaño antes de guardar evidencia o llamar IA. La cédula acepta
> PDF/JPG/PNG; los demás documentos aceptan PDF. Si la carga falla por un problema
> distinto (ej. de conexión), el campo muestra el mensaje que devuelva el servidor
> en ese momento, o en su defecto *"No se pudo subir el documento. Intente nuevamente."*
> como mensaje de reserva.

### 5.3 Documentos que carga el operador interno (Cargar Formulario Manual)

Desde el detalle de un expediente, el botón **Cargar Formulario Manual** abre un modal con:

- **Archivo PDF** — único documento que maneja este modal (no hay selector de tipo de documento; siempre reemplaza/agrega el formulario oficial).
- **Justificación** (obligatoria) — *"Uso interno — requerido por compliance para la trazabilidad (mín. 20 caracteres)."* Mínimo 20 caracteres, máximo 1000, con contador visible. Si no alcanza el mínimo, aparece **"Mínimo 20 caracteres"** en rojo.
- Aviso fijo: *"Al confirmar, el formulario pasará a estado **Enviado** para su respectiva validación y alertas."*
- Botones: **Cancelar** / **Confirmar Carga** (cambia a "Cargando..." mientras procesa).

**Límite de tamaño:** solo PDF, y el mismo límite de 15 MB que el formulario público (configurable en el servidor con `MAX_UPLOAD_SIZE_MB`). **Si el archivo no es PDF, el botón "Confirmar Carga" simplemente permanece deshabilitado**, sin mostrar ningún mensaje explicando por qué. Si el archivo supera el límite, la pantalla no lo valida antes de subirlo: el servidor responde con *"El archivo supera el límite permitido de 15 MB."* y ese es el aviso que verá el operador.

### 5.4 Ver y descargar documentos ya cargados

En el detalle del expediente, la sección **"Documentos Adjuntos (N)"** lista todos los documentos del expediente en una tabla con columnas: **Documento, Tipo, Tamaño, Cargado por, Fecha de carga, Acciones**. Cada fila tiene un botón de descarga individual. Arriba de la tabla hay un botón **Descargar todos** (deshabilitado si no hay documentos). Si el expediente no tiene documentos: *"No hay documentos adjuntos en este formulario."*

### 5.5 Errores comunes

| Situación | Dónde ocurre | Qué significa | Qué hacer |
|---|---|---|---|
| "El archivo supera el límite permitido de 15 MB." | Formulario público (contraparte) | El archivo pesa más de lo permitido — mensaje mostrado en rojo debajo del campo de ese documento específico | Pida al destinatario cargar una versión más liviana del archivo |
| "Extensión no permitida..." o "Tipo de archivo no permitido..." | Formulario público (contraparte) | El archivo no cumple el formato permitido para ese tipo documental | Pida cargar PDF, salvo cédula del representante que también acepta JPG/PNG |
| "Debe cargar el documento obligatorio..." | Formulario público (contraparte) | El usuario intentó radicar sin los seis documentos requeridos activos | Pida cargar los documentos faltantes y reenviar |
| "No se pudo subir el documento. Intente nuevamente." | Formulario público (contraparte) | Mensaje de reserva, solo aparece si el problema NO fue de tamaño (ej. de conexión) | Pida al destinatario reintentar; si persiste, repórtelo al área técnica |
| Botón "Confirmar Carga" no se activa (carga manual) | Portal interno | El archivo elegido no es PDF, o la justificación tiene menos de 20 caracteres | Verifique que el archivo sea PDF y complete la justificación |
| "El archivo supera el límite permitido de 15 MB." | Portal interno, carga manual | El PDF pesa más del límite configurado en el servidor | Reduzca el peso del PDF o pida al área técnica revisar el límite |
| "Error al cargar el formulario. Intente nuevamente." | Portal interno, carga manual | Error genérico del servidor, sin detalle | Verifique el peso del PDF; si persiste, repórtelo al área técnica |

### 5.6 Cosas importantes a tener en cuenta

- **El límite de tamaño es el mismo en ambos lados:** 15 MB por archivo, tanto para lo que sube la contraparte como para la carga manual del operador (solo PDF). Ambos valores se toman de la misma configuración del servidor.
- El formulario público **ya muestra el motivo real cuando un archivo supera los 15 MB** o cuando el formato no es permitido. Solo si el mensaje es el de reserva ("No se pudo subir el documento...") la causa es otra cosa (ej. conexión).
- Los seis documentos del paso público son obligatorios para radicar; si falta uno, el acceso sigue activo hasta que la contraparte complete la carga.
- La carga manual interna (portal interno) **todavía no explica en pantalla** por qué el botón de confirmar sigue apagado — revise primero que el archivo sea PDF y la justificación tenga al menos 20 caracteres.

---

## 6. Preguntas frecuentes y solución de problemas

### 6.1 Inicio de sesión y permisos

**No puedo entrar al portal / me pide iniciar sesión todo el tiempo.**
El portal exige iniciar sesión (Keycloak) antes de mostrar cualquier pantalla — no hay forma de navegarlo sin sesión activa. Si ve el mensaje *"Error al conectar con el servidor de autenticación. Verifique que Keycloak esté disponible."*, el problema es del servicio de autenticación, no de su usuario — repórtelo al área técnica.

**Estaba trabajando y de repente volví a la pantalla de login, sin ningún aviso.**
Es el comportamiento esperado cuando su sesión expira o el token deja de ser válido: el portal intenta renovarla en silencio y, si no puede, lo redirige automáticamente al login **sin mostrar un mensaje de "sesión expirada"**. No perdió nada guardado que ya hubiera confirmado (accesos creados, decisiones tomadas); simplemente vuelva a iniciar sesión y continúe.

**No veo ningún acceso o expediente, o la lista aparece con error.**
Recuerde que el portal filtra lo que ve **según el tipo de contraparte de su rol** (Cliente y/o Proveedor, ver [3.4](#34-cómo-leer-cada-tarjeta)/[4.3](#43-vista-de-lista)) — no existe un rol "administrador" que vea todo sin distinción. Si su usuario no tiene asignado `acceso_clientes` ni `acceso_proveedores`, el backend rechaza la consulta, y la pantalla muestra el error *"No se pudieron cargar los accesos/formularios. Intente nuevamente."* (no una lista vacía ni el texto "Acceso denegado"). Si cree que debería tener acceso, contacte a quien administra los roles en Keycloak.

**¿Dónde cierro sesión?**
Botón **"Cerrar sesión"**, en la barra superior del portal, junto a su correo.

### 6.2 Preguntas frecuentes por proceso

**Un cliente/proveedor dice que no le llegó el correo con las credenciales.**
Primero revise si todavía está dentro de los primeros 10 minutos desde que lo creó, en el mismo navegador: puede ir a **Ver accesos**, hacer clic en la tarjeta y compartirle el código/PIN/enlace usted mismo por otro medio (ver [2.6](#26-qué-pasa-después-de-crear-el-acceso)). Si ya pasó esa ventana, confirme en [Accesos creados](#3-accesos-creados) que el acceso exista y esté "Activo", y genere un **reenvío** desde [Crear acceso manual](#2-crear-acceso-manual) creando el acceso de nuevo con el mismo correo (sección [2.5](#25-si-ya-existe-un-acceso-activo-para-ese-correo)). Tenga presente que el reenvío invalida el PIN anterior, no extiende la vigencia original, y solo puede solicitarse una vez cada 2 minutos por ese correo (ver [2.9](#29-por-qué-el-sistema-limita-los-reenvíos-a-uno-cada-2-minutos)).

**El destinatario dice que el enlace "ya no funciona".**
Si le sale *"Este enlace ya se usó o no es válido…"*, es lo esperado: el enlace sirve una sola vez (también se gasta si lo abrió otra persona o desde un correo reenviado). Pídale que entre con el código de petición y el PIN del mismo correo. Si no los tiene, genere un **reenvío** (sección [2.5](#25-si-ya-existe-un-acceso-activo-para-ese-correo)).

Si le sale un aviso de vencido, revise el estado del acceso en [Accesos creados](#3-accesos-creados): si está "Expirado" (venció el plazo de 15 días hábiles) o "Consumido" (ya se usó para enviar el formulario), no puede reutilizarse. Genere un acceso nuevo.

**El destinatario dice que el formulario lo sacó a la pantalla de ingreso.**
La sesión de la contraparte se cierra tras una hora sin actividad (con un aviso cinco minutos antes), al cabo de 12 horas o si usted reenvió el acceso con un PIN nuevo. Lo que guardó no se pierde: que vuelva a entrar con código y PIN (el más reciente). Detalle para el área técnica en el [runbook](../operacion/RUNBOOK_OPERATIVO.md#acceso-contraparte).

**El destinatario no pudo descargar el PDF después de enviar.**
La descarga usa la sesión abierta en el formulario; si la cerró, ya no puede descargarlo desde ahí. Descárguelo usted desde el detalle del expediente (historial de versiones del formulario) y envíeselo.

**Ya diligenció el formulario, pero no lo veo en "Formularios recibidos".**
Primero haga clic en **Actualizar** — recuerde que la lista no se actualiza sola (ver más abajo). Si después de actualizar sigue sin aparecer, confirme en [Accesos creados](#3-accesos-creados) si el acceso pasó a estado "Consumido" (significa que sí se envió). Si sigue "Activo", el destinatario no ha completado el envío todavía.

**El estado que veo en pantalla no coincide con lo que me dice un compañero o la contraparte.**
Es casi siempre porque la pantalla lleva un rato abierta y no se refresca sola: ninguna vista del portal se actualiza en tiempo real (ver [6.4](#64-cosas-que-el-sistema-no-hace-para-no-asumir-de-más)). Haga clic en **Actualizar** en "Accesos creados"/"Formularios recibidos", o si está dentro del detalle de un expediente, vuelva a la lista, actualice, y vuelva a abrirlo — el detalle no tiene su propio botón de actualizar.

**Rechacé un formulario por error, ¿puedo deshacerlo?**
No hay botón de "deshacer rechazo" (ver [4.5.2](#452-rechazar)). Pero el botón **Cargar Formulario Manual** sigue disponible en un expediente rechazado y lo devuelve a Enviado al cargar un PDF; no notifica a la contraparte. Consúltelo con el área responsable antes de usarlo. Si la contraparte debe volver a diligenciar el formulario desde cero, genere un nuevo acceso manual.

**Aprobé o devolví un formulario por error.**
Estas sí se pueden revertir mientras el expediente no haya avanzado más: use **Deshacer aprobación** (si sigue en Validado) o **Deshacer devolución** (si sigue en En corrección) — ver [4.5.1](#451-aprobar) y [4.5.3](#453-devolver-para-corrección).

**No sé por qué no puedo Aprobar/Rechazar/Devolver un expediente.**
Estas tres acciones solo aparecen cuando el expediente está en estado **"Enviado"**. Si ya está en otro estado (Validado, Rechazado, En corrección, Pendiente firma, Firmado, Cerrado), el botón correspondiente no se muestra — revise el badge de estado en el encabezado del detalle.

**Un cliente/proveedor no puede subir un documento en el formulario.**
Pídale que se fije en el mensaje en rojo que aparece justo debajo del campo del documento: si dice que el archivo supera los 15 MB, esa es la causa exacta y la solución es cargar una versión más liviana (ver [5.2](#52-documentos-que-carga-la-contraparte-formulario-público)). Si en cambio ve el mensaje genérico "No se pudo subir el documento. Intente nuevamente.", la causa es otra cosa (ej. de conexión) — pídale reintentar y, si persiste, repórtelo al área técnica.

**¿Cuánto tiempo tengo para volver a ver un PIN recién generado?**
10 minutos, y **solo desde el mismo navegador/sesión donde lo creó** — ver [2.6](#26-qué-pasa-después-de-crear-el-acceso) y [3.5](#35-al-hacer-clic-en-una-tarjeta). Pasada esa ventana, o desde otro navegador, no hay forma de recuperarlo: hay que generar un reenvío.

### 6.3 Glosario de mensajes del sistema

| Mensaje / situación | Dónde aparece | Sección |
|---|---|---|
| "Error al conectar con el servidor de autenticación..." | Al abrir el portal | [6.1](#61-inicio-de-sesión-y-permisos) |
| "Seleccione el tipo de contraparte" / "Ingrese la razón social" / "Ingrese el correo electrónico" | Crear acceso manual | [2.7](#27-errores-comunes-en-esta-pantalla) |
| "Ingrese un correo electrónico válido" | Crear acceso manual | [2.7](#27-errores-comunes-en-esta-pantalla) |
| "Ya existe un acceso activo para este correo electrónico" | Crear acceso manual | [2.5](#25-si-ya-existe-un-acceso-activo-para-ese-correo) |
| "Demasiadas solicitudes. Debe esperar N segundos..." | Crear acceso manual / reenvío | [2.7](#27-errores-comunes-en-esta-pantalla), motivo en [2.9](#29-por-qué-el-sistema-limita-los-reenvíos-a-uno-cada-2-minutos) |
| "No se pudieron cargar los accesos. Intente nuevamente." | Accesos creados | [3.6](#36-errores-comunes-en-esta-pantalla) |
| "Ventana de gracia concluida" | Accesos creados (clic en tarjeta) | [3.5](#35-al-hacer-clic-en-una-tarjeta) |
| "No hay accesos creados aún." / "Ningún acceso coincide con los filtros seleccionados." | Accesos creados | [3.4](#34-cómo-leer-cada-tarjeta) |
| "Aún no hay formularios enviados..." / "Ningún formulario coincide con los filtros seleccionados." | Formularios recibidos | [4.3](#43-vista-de-lista) |
| "Mínimo 20 caracteres" (motivo de rechazo / especificaciones de devolución / justificación de carga manual) | Rechazar, Devolver, Cargar Formulario Manual | [4.5.2](#452-rechazar), [4.5.3](#453-devolver-para-corrección), [5.3](#53-documentos-que-carga-el-operador-interno-cargar-formulario-manual) |
| "Esta acción es definitiva. El formulario pasará a estado Rechazado..." | Rechazar | [4.5.2](#452-rechazar) |
| "No se pudo cargar el historial del expediente." | Historial del expediente | [4.7](#47-errores-comunes-en-esta-pantalla) |
| "El archivo supera el límite permitido de 15 MB." / "No se pudo subir el documento. Intente nuevamente." | Formulario público | [5.5](#55-errores-comunes) |
| "Error al cargar el formulario. Intente nuevamente." | Cargar Formulario Manual | [5.5](#55-errores-comunes) |
| "Error al enviar a firma" / "Error al verificar el estado" / "Error al cancelar la firma" / "Error al reabrir la revisión" | Ciclo de firma electrónica (Validado / Pendiente firma / Firmado) | [7.10](#710-errores-comunes-en-esta-sección) |
| "Error al cargar el reporte final. Intente nuevamente." | Cerrar Expediente | [7.10](#710-errores-comunes-en-esta-sección) |
| "Las nuevas consultas no están disponibles para esta sesión." | Verificar SAGRILAFT | [7.6](#76-verificar-sagrilaft-consultas-en-listas-cautelares) |
| "Reintentar seguimiento" / aviso de conexión | Verificar SAGRILAFT | [7.6](#76-verificar-sagrilaft-consultas-en-listas-cautelares) |
| "Error al procesar la reapertura. Intente nuevamente." | Reabrir Actualización | [7.10](#710-errores-comunes-en-esta-sección) |

### 6.4 Cosas que el sistema NO hace (para no asumir de más)

- No hay un rol "administrador" con permisos superiores — todos los usuarios con el rol correcto de una contraparte tienen las mismas capacidades sobre esos expedientes.
- No hay bloqueo de cuenta por intentos fallidos de login. El API lleva un conteo en memoria de los fallos de autenticación por IP y emite una alerta en el log a partir de 10 fallos en 5 minutos, pero no bloquea al usuario. Además hay límites de solicitudes por minuto en ciertos endpoints.
- No hay mensaje de "sesión expirada": si la sesión vence, el portal redirige al login. Si el usuario autenticado no tiene roles de contraparte, el backend rechaza la consulta, pero la pantalla muestra un error genérico (ver [6.1](#61-inicio-de-sesión-y-permisos)).
- Un rechazo no tiene "deshacer". Sí puede volver a Enviado con **Cargar Formulario Manual** (ver [4.8](#48-cosas-importantes-a-tener-en-cuenta)).
- **Ninguna pantalla se actualiza sola ni avisa de cambios en tiempo real.** "Accesos creados" y "Formularios recibidos" cargan los datos una sola vez al entrar y se quedan así hasta que usted haga clic en **Actualizar**; el detalle de un expediente ni siquiera tiene ese botón — solo se refresca cuando usted ejecuta una acción ahí mismo. Antes de decidir algo basándose en un estado que lleva rato mirando, actualice.

---

## 7. Firma electrónica y cierre del expediente

### 7.1 Objetivo

Una vez un formulario fue **Aprobado** (sección [4.5.1](#451-aprobar)), el expediente sigue un ciclo adicional: enviarlo a firma electrónica, esperar que la contraparte firme, y finalmente cerrar el expediente. Esta sección documenta ese ciclo, los botones adicionales del detalle del expediente (cierre y reapertura) y la consulta en listas cautelares de la pestaña **Verificar SAGRILAFT**.

### 7.2 Estado Validado — enviar a firma

Banner: **"Formulario listo para firma electrónica"** — *"El formulario fue validado. Envíelo a ZohoSign para que la contraparte firme."*

- **Enviar a firma**: pasa el expediente a **Pendiente firma**. No pide ningún dato adicional ni confirmación.
- **Deshacer aprobación**: pide confirmación del navegador (*"¿Está seguro de que desea deshacer la aprobación de este formulario?"*) y regresa el expediente a **Enviado**.

Si algo falla: *"Error al enviar a firma. Intente nuevamente."* o *"Error al deshacer aprobación."*

### 7.3 Estado Pendiente firma — verificar o cancelar

Banner: **"Firma electrónica pendiente"** — *"Se envió la solicitud de firma a ZohoSign. Esperando que la contraparte firme."*

- **Verificar estado**: consulta a ZohoSign. Si ya se firmó, el expediente pasa a **Firmado** automáticamente. Si ZohoSign indica que la solicitud fue rechazada, venció o fue revocada, el expediente vuelve a **Validado** sin que usted lo pida. No abre ningún modal.
- **Cancelar firma**: abre el modal **"Cancelar firma electrónica"**, que exige un **"Motivo de la cancelación"** de mínimo 20 caracteres (el botón se activa solo al cumplirlo). El modal advierte: *"La solicitud de firma en ZohoSign será cancelada (recall) y se notificará a los destinatarios. El expediente volverá al estado Validado."*

  > ⚠️ **A diferencia del motivo de rechazo (sección [4.5.2](#452-rechazar)), este motivo de cancelación SÍ es visible para la contraparte** — el propio modal lo etiqueta como "(Visible para la contraparte)". Redáctelo pensando en que el destinatario lo va a leer.

Si algo falla: *"Error al verificar el estado. Intente nuevamente."* o *"Error al cancelar la firma. Intente nuevamente."*

### 7.4 Estado Firmado — descargar o reabrir revisión

Banner: **"Documentos firmados electrónicamente"** — *"La contraparte firmó el formulario y Certificado vía ZohoSign."*

- **Descargar firmado**: descarga el documento ya firmado.
- **Reabrir revisión**: abre el modal **"Reabrir revisión"**, con un **"Motivo de reapertura"** obligatorio (mínimo 20 caracteres). Advierte: *"El documento firmado se conservará y el expediente volverá a 'Formulario recibido — pendiente de revisión'."* — es decir, **regresa el expediente al estado Enviado**, para repetir Aprobar/Rechazar/Devolver si algo se detectó mal después de firmado.

Si algo falla: *"Error al reabrir la revisión."*

### 7.5 Estado Cerrado

Si el expediente tiene documento firmado disponible, el banner muestra **"Expediente cerrado"** — *"El expediente está cerrado. El documento firmado se conserva como evidencia."*, con el botón **Descargar firmado**. Si no hay documento firmado disponible (por ejemplo, un cierre por "No continuación de diálogos" sin firma), no aparece ningún banner en esta sección.

La acción para reabrir un expediente cerrado es **Reabrir Actualización** (ver [7.9](#79-reabrir-actualización)), visible en el encabezado. Además, el encabezado sigue mostrando **Cerrar Expediente**, que no se bloquea por el estado Cerrado. Solo **Cargar Formulario Manual** queda deshabilitado. Un expediente cerrado se puede seguir consultando en listas cautelares desde la pestaña **Verificar SAGRILAFT**.

### 7.6 Verificar SAGRILAFT (consultas en listas cautelares)

En la pestaña **Verificar SAGRILAFT** se consulta si una persona o una empresa aparece en listas cautelares (OFAC, ONU, PEP, Procuraduría, etc.). La consulta la hace un proveedor externo, **Tusdatos**. El resultado es una alerta para que una persona lo revise: **nunca aprueba, rechaza ni cambia el estado del expediente**, y se puede usar con el expediente en cualquier estado.

> ⚠️ **Hoy el portal consulta el ambiente de pruebas de Tusdatos.** Verá el aviso *"Tusdatos está en modo de pruebas (sandbox): las consultas nuevas dan resultados de ejemplo que no corresponden a personas ni empresas reales…"*. Mientras aparezca, los resultados **no sirven para tomar decisiones**: solo responden a los documentos de prueba de Tusdatos, y cualquier otro documento termina sin resultado. Cada consulta hecha así queda marcada **"PRUEBA (sandbox)"** en el historial y **"CONSULTA DE PRUEBA"** en su detalle.

**Paso a paso:**

1. Busque el expediente por razón social o código de petición y haga clic en su tarjeta. **← Volver a la búsqueda** regresa a la lista.
2. En **Datos a consultar en Tusdatos**, escriba a mano los datos de la persona o empresa (no se toman del expediente):
   - **Tipo de documento:** cédula de ciudadanía, cédula de extranjería, pasaporte o NIT.
   - **Número de documento.** El NIT va sin dígito de verificación; si lo escribe con puntos o con el dígito separado por guion (*900.123.456-7*), el sistema lo envía como lo pide Tusdatos (*900123456*). Si el dígito va pegado sin guion (*9001234567*), se envía tal cual y Tusdatos no encontrará el NIT.
   - **Nombre completo**, solo con pasaporte.
   - **Fecha de expedición**: obligatoria con cédula de extranjería y opcional con cédula de ciudadanía.
3. Haga clic en **Generar reporte**. Aparece un resumen, *"Verifique los datos antes de consultar"*, con el número tal como lo recibirá Tusdatos. Revíselo y haga clic en **Confirmar y generar reporte**, o en **Corregir datos** si algo está mal.
4. La consulta se procesa en segundo plano; tarda en promedio un minuto y la pantalla se actualiza sola. Si se pierde la conexión, el portal reintenta; tras tres fallos muestra **Reintentar seguimiento**, que no crea una consulta nueva.
5. En **Historial**, haga clic en una consulta para ver su detalle.

Cada reporte consulta **un solo documento**. Para revisar la empresa y su representante legal, genere dos reportes.

**Créditos:** cada consulta nueva gasta un crédito de Tusdatos. Si el mismo documento ya se consultó **en este expediente** en las últimas 6 horas, el portal le muestra esa consulta en vez de hacer otra y se lo avisa. Para hacer una consulta nueva de todos modos está **"Forzar actualización"**, que pide confirmación porque gasta un crédito.

**Qué se revisa:** OFAC (por documento y por nombre), ONU, INTERPOL, EUROPOL, Listas y PEP (por documento, por nombre y por función pública en Colombia), CIDOB, Procuraduría, Contraloría y Policía. Para una empresa (NIT) solo aplican OFAC, ONU, Listas y PEP, Procuraduría y Contraloría.

**Cómo leer el resultado:**

- **Sin candidatos:** Tusdatos revisó todas las fuentes y no encontró nada. No es un certificado de no inclusión.
- **Con candidatos:** hay registros para revisar. Un candidato es una alerta, no una conclusión: usted decide si se trata de la misma persona. Cada registro se revisa por separado.
- **Parcial** o **Fallida:** alguna fuente no se pudo consultar. **No lo lea como "sin coincidencias".**
- En cada registro de Listas y PEP aparecen el nombre de la lista y la categoría tal como los envía Tusdatos. Si el documento del registro no es el que usted consultó (pasa con homónimos), el portal lo marca en rojo: **"El documento no coincide"**.
- Si sale en rojo **"Documento no validado"**, Tusdatos no pudo comprobar el documento contra la fuente oficial. No dé por bueno un resultado sin candidatos hasta revisar el número y el tipo de documento.
- Si el documento no existe, la consulta termina con un mensaje que empieza por **"Tusdatos no encontró…"** (por ejemplo, el NIT en el registro mercantil o la cédula de extranjería en Migración Colombia). Revise el número antes de repetirla.
- El nivel de riesgo que calcula Tusdatos aparece solo como referencia; no es una decisión de cumplimiento.

**Fuentes pendientes y «Reintentar fuentes pendientes»:**

- Si alguna fuente de Tusdatos está caída, la consulta se hace igual. Esa fuente queda **"No se pudo consultar"** (con el motivo "caída o en mantenimiento" si Tusdatos lo informó) y la consulta queda **Parcial** o **Fallida**, con un aviso de **fuentes pendientes**. No hace falta repetirla.
- Tusdatos vuelve a intentar esas fuentes por su cuenta cada 15 minutos durante las primeras 72 horas, sin gastar crédito, y el sistema revisa su reporte durante 7 días. Cuando una fuente pendiente se completa, aparece en el historial una consulta nueva marcada **"actualizada por Tusdatos"**. La consulta anterior no cambia.
- Si una fuente que estaba pendiente llega con registros, esa consulta nueva aparece marcada **"HALLAZGO NUEVO: requiere revisión"**. Revísela aunque ya haya revisado la anterior.
- En el detalle está el botón **"Reintentar fuentes pendientes"**. Las primeras 72 horas aparece deshabilitado, porque Tusdatos todavía está reintentando. Después, úselo cuando lo necesite: pide a Tusdatos que vuelva a consultar las fuentes pendientes de esa persona, **no es una consulta nueva y no gasta crédito**. No hay un máximo, pero entre dos recargas de la misma persona hay que esperar 30 minutos (el botón dice desde qué hora). El resultado aparece como **"reintento pedido en el portal"**. Si Tusdatos informa que todas esas fuentes siguen caídas, la recarga no se pide y el mensaje lo explica. El botón no se puede usar si hay una consulta más reciente o en curso de ese documento: úselo desde esa.
- **Consulta indeterminada:** se envió a Tusdatos y no llegó respuesta, o Tusdatos no entregó su reporte. No se repite sola, para no cobrar dos veces. En su detalle aparece el **"Historial de eventos"**: cuándo se registró, si se envió a Tusdatos (en ese momento se consume el crédito) y cómo terminó. Revíselo antes de usar "Forzar actualización".

**Revisión humana:** en el detalle de la consulta registre su decisión (*Requiere información*, *Coincidencia descartada* o *Identidad corroborada*) con una justificación obligatoria. Puede aplicarla a toda la consulta o a un registro concreto, y corregir una revisión anterior creando una nueva. Las revisiones no cambian el resultado ni el expediente.

> ℹ️ **Permisos:** el acceso de clientes o de proveedores basta para todas las funciones de listas sobre los expedientes de su tipo. Si aparece *"Las nuevas consultas no están disponibles para esta sesión."*, la consulta está desactivada por configuración o su usuario no tiene ese acceso; el historial sigue visible.

En el ambiente de desarrollo existen otras formas de consulta (simulada y por archivos de OFAC), con niveles ALTA, MEDIA y BAJA. No se usan en staging ni en producción; se explican en la [documentación técnica](../listas/ARQUITECTURA_LISTAS.md).

### 7.7 Descargar las evidencias de una consulta

En el detalle de una consulta hay tres tipos de evidencia. Quien tenga acceso al expediente puede descargarlas, y cada descarga queda registrada.

- **PDF oficial de Tusdatos** (en *"Reporte oficial de Tusdatos"*, botón **"Descargar PDF oficial"**): es el reporte oficial del proveedor y la descarga principal. Trae información de todas las fuentes de Tusdatos, no solo de las de SAGRILAFT. Si todavía no ha llegado, la pantalla lo dice; en el modo de pruebas nunca llega.
- **Capturas de cada fuente** (botón **"Ver captura de la fuente"**): una imagen de lo que vio Tusdatos al consultar OFAC, ONU, INTERPOL, EUROPOL, CIDOB, Procuraduría o Policía. Listas y PEP no tiene captura.
- **Constancia técnica del sistema** (en la sección desplegable **"Auditoría"**, botón **"Descargar constancia"**): documento de auditoría interna con los datos de la consulta y el estado de cada fuente. **No es el informe oficial.** Las consultas indeterminadas no tienen constancia; en su lugar muestran el **"Historial de eventos"**.

Descargar una evidencia no repite la consulta. Siempre es el mismo archivo que se guardó al terminar, y no incluye las revisiones humanas posteriores.

### 7.8 Cerrar Expediente

Botón **"Cerrar Expediente"**, visible siempre en el encabezado del expediente, incluso si ya está Cerrado: el sistema no bloquea cerrarlo de nuevo. Abre el modal **"Cerrar expediente"** — *"Seleccione la causal de cierre. El informe final en PDF es obligatorio, excepto cuando el proceso termina por no continuación de diálogos."*

| Campo | Obligatorio | Detalle |
|---|---|---|
| **Causal de cierre** | Sí | Una de tres opciones: "Cierre aprobado con informe final", "Cierre rechazado con informe final", "No continuación de diálogos" |
| **Informe final PDF** | Sí, salvo con la causal "No continuación de diálogos" (ahí queda opcional) | Solo PDF |
| **Comentario** | No | Uso interno, para auditoría. Se ve en el historial del expediente como «Justificación» y en el reporte de auditoría |

El modal advierte: *"Atención. Esta acción cambiará el estado de la carpeta a Cerrado. Si es una actualización periódica, podrá reabrirse luego conservando el historial."* — esta advertencia es la única confirmación; no hay un segundo paso de "¿está seguro?". Confirme con **"Finalizar Proceso"**.

Si algo falla: el error del servidor se muestra dentro del modal, o el mensaje genérico *"Error al cargar el reporte final. Intente nuevamente."*

### 7.9 Reabrir Actualización

Botón visible en el encabezado **solo cuando el expediente ya está Cerrado**. Abre el modal **"Reabrir actualización"** — *"La carpeta volverá a estado En corrección para continuar el ciclo periódico. Los documentos y reportes finales existentes se conservarán. Se notificará al destinatario."*

Pide especificaciones de lo que se debe actualizar (mínimo 20 caracteres) y, opcionalmente, el mismo selector de campos específicos por casillas que en [Devolver](#453-devolver-para-corrección) — con el mismo comportamiento: el botón de confirmar solo depende del mínimo de caracteres, así que también aquí puede confirmar sin marcar ninguna casilla (no recomendado por la misma razón: el destinatario pierde el listado puntual de campos en el correo). Al confirmar aparece una segunda ventana, **"¿Confirmar reapertura?"** — *"El expediente será reabierto para actualización y se notificará al remitente. ¿Desea continuar?"* — confirme con **Sí, reabrir**.

El expediente pasa a **En corrección** y se notifica al destinatario. Si no se pudo enviar el correo (por ejemplo, no hay destinatario registrado), aparece un aviso ámbar indicándolo — el expediente igual queda reabierto.

> ⚠️ **No confundir con "Reabrir revisión"** (sección [7.4](#74-estado-firmado--descargar-o-reabrir-revisión)): esa acción solo aplica en estado Firmado y devuelve el expediente a **Enviado** (para repetir Aprobar/Rechazar/Devolver); "Reabrir Actualización" solo aplica en estado Cerrado y devuelve el expediente a **En corrección** (para que la contraparte actualice información).

### 7.10 Errores comunes en esta sección

| Situación | Qué significa | Qué hacer |
|---|---|---|
| "Error al enviar a firma. Intente nuevamente." | Falló el envío a ZohoSign | Reintente; si persiste, repórtelo al área técnica |
| "Error al verificar el estado. Intente nuevamente." | Falló la consulta a ZohoSign | Reintente en unos minutos |
| "Error al cancelar la firma. Intente nuevamente." | Falló la cancelación en ZohoSign | Reintente; verifique el motivo (mínimo 20 caracteres) |
| "Error al reabrir la revisión." | Falló la reapertura desde Firmado | Reintente; si persiste, repórtelo al área técnica |
| "Error al cargar el reporte final. Intente nuevamente." | Falló el cierre del expediente | Verifique que el informe final sea PDF y que la causal esté seleccionada |
| "Error al procesar la reapertura. Intente nuevamente." | Falló "Reabrir Actualización" | Verifique que las especificaciones tengan al menos 20 caracteres |

### 7.11 Cosas importantes a tener en cuenta

- El motivo de **cancelar firma** es visible para la contraparte (a diferencia del motivo de rechazo, que es interno) — redáctelo con eso en mente.
- Hay **dos acciones de "reabrir" distintas y no intercambiables**: "Reabrir revisión" (Firmado → Enviado) y "Reabrir Actualización" (Cerrado → En corrección).
- **Cerrar Expediente** no pide una segunda confirmación además de la advertencia dentro del modal — revise bien la causal y el informe final antes de hacer clic en "Finalizar Proceso".
- La consulta en listas cautelares (pestaña **Verificar SAGRILAFT**) no depende del estado del expediente ni lo modifica; puede usarla en cualquier punto del proceso, siempre que esté habilitada por configuración y su usuario tenga el permiso (ver [7.6](#76-verificar-sagrilaft-consultas-en-listas-cautelares)).
