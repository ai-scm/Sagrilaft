# Manual de Usuario — Formulario Público SAGRILAFT (Contraparte)

> Manual dirigido a la **contraparte** (cliente o proveedor) que diligencia el formulario de vinculación o actualización SAGRILAFT. No requiere usuario ni contraseña propios: se usa el enlace (sirve una sola vez) o el código de petición y el PIN que la empresa envía por correo electrónico.

## Cómo usar este manual

Cada sección corresponde a una pantalla o un paso del formulario: para qué sirve, qué pide, qué pasa después y qué hacer si algo sale mal. Puede ir directo a la sección que necesite desde el índice.

Este manual se redactó revisando directamente el código del formulario público, no a partir de una descripción aproximada. Donde el sistema tiene un comportamiento que no pudo confirmarse con certeza, o donde se detectó una inconsistencia interna del propio sistema, este manual lo indica explícitamente en vez de inventar una respuesta.

## Índice

1. [Cómo ingresar al formulario](#1-cómo-ingresar-al-formulario)
2. [Cómo está organizado el formulario](#2-cómo-está-organizado-el-formulario)
3. [Paso 1 — Documentos Adjuntos](#3-paso-1--documentos-adjuntos)
4. [Paso 2 — Clasificación e Información Básica](#4-paso-2--clasificación-e-información-básica)
5. [Paso 3 — Representante Legal o Persona Natural](#5-paso-3--representante-legal-o-persona-natural)
6. [Paso 4 — Junta Directiva y Accionistas (solo Persona Jurídica)](#6-paso-4--junta-directiva-y-accionistas-solo-persona-jurídica)
7. [Paso 5 — Información Financiera](#7-paso-5--información-financiera)
8. [Paso 6 — Referencias Comerciales y Bancarias](#8-paso-6--referencias-comerciales-y-bancarias)
9. [Paso 7 — Clasificación, Contactos e Información Bancaria](#9-paso-7--clasificación-contactos-e-información-bancaria)
10. [Paso 8 — Declaraciones y Firma](#10-paso-8--declaraciones-y-firma)
11. [Guardado automático y cómo continuar más tarde](#11-guardado-automático-y-cómo-continuar-más-tarde)
12. [Si le devuelven el formulario para corregir](#12-si-le-devuelven-el-formulario-para-corregir)
13. [Envío final del formulario](#13-envío-final-del-formulario)
14. [Preguntas frecuentes y solución de problemas](#14-preguntas-frecuentes-y-solución-de-problemas)

---

## 1. Cómo ingresar al formulario

![Pantalla de Login - Ingreso seguro](./contraparte/contraparte-01-login.png)

### Objetivo

Entrar al formulario para empezar a diligenciarlo o para continuar donde lo dejó.

### Paso a paso

Hay dos formas de entrar, y ambas están disponibles en el sistema:

**A) Por el enlace que le enviaron por correo.** Si hace clic en el enlace que recibió y este todavía es válido, entra directo al formulario sin necesidad de escribir nada más. **El enlace sirve una sola vez:** después de usarlo, para volver a entrar use el código de petición y el PIN que vienen en el mismo correo. Por seguridad, el enlace desaparece de la barra de direcciones apenas entra.

**B) Por código de petición y PIN**, en la pantalla de ingreso ("Portal de Diligenciamiento — Acceso Seguro"):

1. Escriba su **Código de petición** (por ejemplo: `SAG-3A7F2B1C`).
2. Escriba su **PIN de acceso** (8 caracteres).
3. Haga clic en **Ingresar**.

Ambos campos se convierten a mayúsculas al enviar, así que no importa si los escribe en minúscula. Mientras escribe, el campo muestra lo que usted teclea.

Si el sistema detecta que usted ya había empezado a diligenciar el formulario en este mismo computador/navegador (aunque no lo haya enviado), en vez del texto de instrucciones verá un aviso "**Borrador guardado: {fecha}**" indicándole que puede retomarlo ingresando su PIN. Si prefiere entrar con otro código y PIN distintos, hay un botón **"Ingresar con otras credenciales"** para descartar ese borrador guardado en este dispositivo.

### Qué pasa después

Si sus datos son correctos, entra al formulario (directo al primer paso, o al paso donde lo dejó si ya había guardado avance).

### Errores comunes en esta sección

| Mensaje | Qué significa | Qué hacer |
|---|---|---|
| "Este enlace ya se usó o no es válido. Ingrese con el código de petición y el PIN que recibió en el mismo correo." | El enlace ya se usó (por usted, por otra persona o desde un correo reenviado) | Ingrese con el código de petición y el PIN |
| "Código de petición o PIN incorrecto. Verifique los datos." | Alguno de los dos datos está mal escrito, o le reenviaron el acceso y su PIN cambió | Revise que no tenga espacios de más ni caracteres cambiados. Si recibió un correo más reciente, use el PIN de ese correo |
| "Este formulario ya fue enviado y no puede recuperarse." | Con código y PIN, el formulario ya fue radicado anteriormente | No es necesario volver a enviarlo; contacte al área responsable si cree que es un error |
| "El acceso ha expirado. Solicite un nuevo enlace al área responsable." | El plazo para diligenciar el formulario venció. Con el enlace, también aparece si el formulario ya fue enviado | Contacte al área que le envió el acceso. Si cree que ya lo envió, confírmelo ingresando con código y PIN |
| "Su sesión terminó. Ingrese de nuevo con su código de petición y PIN; lo que guardó no se pierde." | La sesión venció o dejó de ser válida (por ejemplo, le reenviaron el acceso con un PIN nuevo) | Ingrese de nuevo con código y PIN |
| "Su sesión se cerró por inactividad. Ingrese de nuevo con su código de petición y PIN; lo que guardó no se pierde." | Pasó una hora sin actividad en el formulario | Ingrese de nuevo con código y PIN |
| "Cerró su sesión. Para continuar, ingrese con su código de petición y PIN." | Usted pulsó **Salir** | Ingrese con código y PIN cuando quiera continuar |
| "Error al conectar con el servidor. Intente nuevamente." | Problema de conexión a internet | Verifique su conexión e intente de nuevo |

### Cosas importantes a tener en cuenta

- Mientras el sistema verifica sus datos, verá el mensaje "Validando acceso seguro...".
- El borrador guardado en su dispositivo (ver [sección 11](#11-guardado-automático-y-cómo-continuar-más-tarde)) es local a ese computador/navegador — no se recupera automáticamente desde otro equipo, solo con su código y PIN.
- **Su sesión:** mientras usted escribe o hace clic, sigue abierta. Si pasa una hora sin actividad, se cierra; cinco minutos antes aparece un aviso con el botón **"Seguir trabajando"**. Por seguridad, una sesión no dura más de 12 horas: al llegar a ese tope, el aviso le pide volver a ingresar con código y PIN. Lo que ya guardó no se pierde.
- **Recargar la página** no lo saca del formulario mientras la sesión esté abierta. **Cerrar la pestaña** sí: al volver, ingrese con código y PIN.
- En el encabezado del formulario está el botón **"Salir"**: guarda su avance en el servidor y cierra la sesión. Úselo sobre todo si está en un computador compartido.
- Puede tener abiertos dos formularios distintos en el mismo navegador, cada uno en su pestaña.

---

## 2. Cómo está organizado el formulario

![Barra de progreso del formulario](./contraparte/contraparte-02-progreso.png)

El formulario tiene **8 pasos**. La barra de progreso en la parte superior muestra el nombre de cada paso y el contador "Paso X de Y" (no lleva números en cada paso):

| # | Nombre en la barra de progreso | Contenido |
|---|---|---|
| 1 | Documentos | Carga de documentos obligatorios |
| 2 | Clasificación | Información básica de la empresa/persona |
| 3 | Representante | Datos del representante legal o de la persona natural |
| 4 | Junta / Accionistas | Junta directiva, accionistas y beneficiario final — **solo si es Persona Jurídica** |
| 5 | Financiera | Información financiera |
| 6 | Referencias | Referencias comerciales y bancarias |
| 7 | Contactos | Clasificación tributaria, contactos e información bancaria para pagos |
| 8 | Declaraciones | Autorización, origen de fondos y datos de firma |

Si al inicio indicó que es **Persona Natural**, el Paso 4 (Junta/Accionistas) no aplica y el sistema lo salta automáticamente — verá un aviso indicando que esa sección no le corresponde.

Puede avanzar con el botón **Siguiente →**, que aparece en todos los pasos salvo el último, donde en su lugar aparece el botón de envío final (ver [sección 13](#13-envío-final-del-formulario)).

Junto a muchos campos verá un ícono de ayuda ("**?**") que abre un panel con una explicación adicional del campo. *(El contenido exacto de cada una de esas ayudas no se documenta en este manual — puede variar campo por campo; consúltelo directamente en el ícono de ayuda del campo que le genere duda.)*

**Instrucción general del formulario:** si alguna información solicitada no aplica a su caso, escriba **"NA"** en el campo correspondiente, en vez de dejarlo vacío. Este aviso aparece de forma colapsable en la parte superior de cada paso.

> ⚠️ **"NA" no se acepta en todos los campos.** Funciona en campos de texto. No se admite en: teléfonos (incluido el fax), correos electrónicos, Código ICA, Código CIIU ni en los campos financieros, que solo aceptan números. En esos casos el sistema no deja avanzar y muestra su propio mensaje de error. Si un dato de esos no aplica a su caso, consúltelo con el área responsable antes de radicar.

---

## 3. Paso 1 — Documentos Adjuntos

![Carga de Documentos Adjuntos](./contraparte/contraparte-03-documentos.png)

### Objetivo

Cargar los documentos que la empresa necesita para procesar su vinculación.

### Documentos requeridos

Los siguientes **6 documentos son obligatorios**, y se le piden siempre, sin importar si usted es persona natural o jurídica:

| Documento | Formato aceptado | Nota |
|---|---|---|
| Cédula del Representante Legal | PDF, JPG o PNG | — |
| Certificado de Existencia y Representación Legal | PDF | No mayor a 30 días |
| Estados Financieros | PDF | — |
| Declaración de Renta | PDF | — |
| RUT (Registro Único Tributario) | PDF | Debe ser del año en curso |
| Certificado Bancario | PDF | — |

> ⚠️ El selector de archivos de su computador le sugerirá estos formatos, pero el sistema no verifica en este paso que el archivo realmente sea del tipo correcto ni revisa su peso — si sube un documento inválido o demasiado pesado, es el sistema el que se lo indicará después de intentar subirlo, con un mensaje de error específico para ese caso (no hay un límite de tamaño documentado que se pueda confirmar de antemano).

### Paso a paso

1. Para cada documento, haga clic en el campo correspondiente y seleccione el archivo desde su computador.
2. Mientras el documento se sube y se analiza, verá el mensaje **"Analizando con IA..."**.
3. Cuando termine, el documento queda marcado con un ✅ y se muestra su nombre y tamaño.
4. Si necesita reemplazar un documento ya cargado, hay un botón para eliminarlo (✕). Al confirmar, el sistema le advierte: *"¿Está seguro de eliminar este documento? Los campos del formulario que fueron pre-llenados a partir de este documento también serán limpiados."*

### Qué pasa después

El sistema analiza automáticamente cada documento con inteligencia artificial y **completa por su cuenta algunos campos del formulario** en los pasos siguientes, a partir de la información que encuentra en el documento. El propio formulario le advierte: *"Cada documento se analiza con IA en el momento de carga. Los campos del formulario se completan solos. (Recuerda validar que todo esté correcto, la IA puede cometer errores)."*

Por eso, aunque un campo aparezca ya diligenciado más adelante, **revíselo igual** antes de continuar — puede tener errores.

Si el análisis automático de un documento falla, el sistema se lo indica y le pide que complete esa información manualmente.

Al subir un documento, el valor que el análisis extrae **reemplaza** lo que ya estuviera escrito en los campos correspondientes. Si usted había escrito un dato a mano, revise que no haya quedado sustituido por el del documento. En ese caso el sistema no muestra advertencia de inconsistencia, así que la revisión depende de usted.

### Errores comunes en esta sección

| Situación | Qué hacer |
|---|---|
| No pudo cargar un documento y no aparece ningún mensaje claro | El sistema muestra "No se pudo subir el documento. Intente nuevamente." bajo el campo — vuelva a intentar la carga de ese mismo documento |
| Falta algún documento obligatorio al intentar avanzar | El sistema le indicará cuál documento específico falta (ej. "RUT (Registro Único Tributario) es obligatorio") |

### Cosas importantes a tener en cuenta

- Los 6 documentos son obligatorios para poder radicar el formulario al final, no solo para avanzar de este paso.
- Si un documento ya fue analizado y usted lo elimina, el sistema vacía **todos** los campos asociados a ese tipo de documento, incluidos los que usted escribió a mano, y también el tipo de persona (que decide si aparece el Paso 4). Por ejemplo, al eliminar el RUT se borran la razón social, el número de identificación, la dirección, el correo y el teléfono. Revise esos campos después de eliminar un documento.

---

## 4. Paso 2 — Clasificación e Información Básica

![Información Básica](./contraparte/contraparte-04-basica.png)

### Objetivo

Registrar la clasificación de su empresa o de usted como persona, y sus datos básicos de contacto.

### Paso a paso

Complete los siguientes datos:

- **Tipo de Contraparte**: Proveedor o Cliente.
- **Tipo de Persona**: Jurídica o Natural. Esta elección determina si más adelante ve o no el Paso 4 (Junta/Accionistas).
- **Tipo de Solicitud**: Vinculación o Actualización.
- **Razón Social**, **Tipo de Identificación** (NIT, Cédula de Ciudadanía, Cédula de Extranjería o Pasaporte) y **Número de Identificación**.
- Si eligió NIT, debe además indicar el **Dígito de Verificación (DV)** — es un único número (0-9). Si no eligió NIT, este campo se completa automáticamente como "NA" y no se puede editar.
- **Dirección**, **País**, **Departamento**, **Ciudad**, **Teléfono**, **Fax**, **Correo electrónico**, **Código ICA** y **Página web**.

### Errores comunes en esta sección

| Mensaje | Qué significa |
|---|---|
| "Dígito de Verificación (DV) es obligatorio para el NIT" | Eligió NIT pero no diligenció el DV |
| "Debe ser un único dígito numérico (0-9)" | El DV escrito no es un solo número |
| 'Debe ser "NA" para este tipo de identificación' | El tipo de identificación no es NIT, pero el DV no quedó en "NA" |
| "Ingrese un correo electrónico válido (ej: nombre@dominio.com)" | El correo no tiene un formato válido |

### Cosas importantes a tener en cuenta

- El número de identificación solo acepta números si eligió Cédula de Ciudadanía, Cédula de Extranjería o NIT; para otros tipos de identificación acepta letras y números, pero no acentos ni símbolos.

---

## 5. Paso 3 — Representante Legal o Persona Natural

![Representante Legal](./contraparte/contraparte-05-representante.png)

### Objetivo

Registrar los datos de quien representa legalmente a la empresa (o, si usted diligencia como persona natural, sus propios datos).

### Paso a paso

Complete: nombre del representante, tipo y número de documento, fecha y ciudad de expedición del documento, nacionalidad, fecha y ciudad de nacimiento, profesión, correo y teléfono del representante, y la dirección/país/departamento/ciudad donde ejerce sus funciones.

Si usted diligencia como **Persona Natural**, además debe completar **Ciudad de Residencia** y **Dirección de Residencia**, que no se piden a Persona Jurídica.

### Cosas importantes a tener en cuenta

- Las fechas de expedición del documento y de nacimiento deberían ser fechas pasadas. El calendario no permite elegir fechas futuras, pero si escribe una fecha futura a mano, el sistema no la rechaza.

---

## 6. Paso 4 — Junta Directiva y Accionistas (solo Persona Jurídica)

> Esta sección solo aparece si en el Paso 2 indicó que es Persona Jurídica. Si es Persona Natural, el sistema la salta automáticamente.

### Objetivo

Registrar a las personas que conforman la Junta Directiva, los accionistas de la empresa y quién es el beneficiario final, tal como están registradas en Cámara de Comercio.

### Paso a paso

El formulario le presenta tres tablas donde puede agregar filas:

1. **Junta Directiva**: cargo (Presidente, Gerente Suplente, Segundo Suplente del Gerente, o los renglones de Junta Directiva Principal), nombre y demás datos de cada persona.
2. **Composición Accionaria**: cada accionista con su porcentaje de participación.
3. **Beneficiario Final**: la persona con su porcentaje de control sobre la empresa.

El formulario también pregunta si alguna de estas personas es una **Persona Expuesta Políticamente (PEP)** — es decir, alguien que maneja recursos públicos, tiene algún grado de poder público o goza de reconocimiento público. Si la respuesta es sí, debe describirlo; si no, debe indicar "No".

### Errores comunes en esta sección

| Situación | Mensaje |
|---|---|
| El porcentaje de participación de un accionista es demasiado bajo | "El % de participación debe ser mayor al 5%" |
| El porcentaje de control del beneficiario final es demasiado bajo | "El % de control debe ser igual o mayor al 25%" |

---

## 7. Paso 5 — Información Financiera

### Objetivo

Registrar los datos financieros de la empresa o persona, que se contrastarán con los Estados Financieros que adjuntó en el Paso 1.

### Paso a paso

Complete: moneda en la que declara (COP, USD, EUR, PEN, BRL, CLP, ARS, MXN, u "Otra" con texto libre), actividad económica, código CIIU (máximo 4 dígitos), ingresos mensuales, egresos mensuales, total de activos, total de pasivos y patrimonio. El campo "Otros Ingresos" no es obligatorio.

### Errores comunes en esta sección

| Mensaje | Qué significa |
|---|---|
| "El valor debe ser mayor o igual a 0" | Este mensaje no aparece en la práctica: los campos financieros solo aceptan dígitos, así que no admiten valores negativos |
| "Máximo 4 dígitos" | Este mensaje no aparece: el código CIIU deja de aceptar caracteres después del cuarto dígito, sin mostrar mensaje |

---

## 8. Paso 6 — Referencias Comerciales y Bancarias

### Objetivo

Registrar referencias comerciales y bancarias, y declarar si su empresa opera en moneda extranjera.

### Paso a paso

Agregue una o más **Referencias Comerciales** (nombre del establecimiento, persona de contacto, teléfono, ciudad) y **Referencias Bancarias** (entidad, producto).

Luego responda: **"¿Realiza Operaciones en Moneda Extranjera?"**. Si responde **Sí**, debe además indicar:
- **Países en los que realiza operaciones**.
- Al menos un **tipo de transacción** (Importación, Exportación, Inversiones, Pago de servicios, u Otras). Si elige "Otras", debe especificar cuáles en un campo adicional.

### Errores comunes en esta sección

| Mensaje | Cuándo aparece |
|---|---|
| 'El campo "Países en los que realiza operaciones" es obligatorio' | Respondió Sí a operaciones en moneda extranjera pero no indicó países |
| "Debe seleccionar al menos un tipo de transacción" | Respondió Sí pero no marcó ningún tipo de transacción |
| 'El campo "¿Cuáles?" es obligatorio cuando selecciona "Otras"' | Marcó "Otras" como tipo de transacción pero no especificó cuáles |

---

## 9. Paso 7 — Clasificación, Contactos e Información Bancaria

### Objetivo

Completar la clasificación tributaria de su empresa (solo Persona Jurídica), registrar contactos operativos, y su información bancaria para pagos.

### Paso a paso

**Clasificación de la empresa y régimen tributario** (solo Persona Jurídica): actividad, sector, superintendencia que la vigila, y una serie de preguntas de Sí/No sobre su situación tributaria (responsable de renta, autorretenedor, responsable de IVA, régimen de IVA, gran contribuyente, entidad sin ánimo de lucro, retención ICA, si es entidad oficial, si está exenta de retención en la fuente, entre otras).

**Contacto**: debe registrar dos personas de contacto, cada una con nombre, cargo, teléfono y correo:
- Persona autorizada para recepción de órdenes de compra y de servicio.
- Persona autorizada para recepción de reportes de pago.

**Información bancaria para pagos** (obligatoria): debe registrar al menos una cuenta bancaria. Cada cuenta requiere sus cuatro datos: entidad, ciudad/oficina, tipo de cuenta (Ahorro, Corriente o Fiducia) y número de cuenta. Si no lo hace, el sistema no le permitirá avanzar desde este paso ni radicar, con el mensaje "Debe registrar al menos un registro en Información Bancaria para Pagos".

---

## 10. Paso 8 — Declaraciones y Firma

### Objetivo

Declarar el origen de sus fondos, aceptar las autorizaciones legales requeridas, y registrar los datos de la firma del representante legal.

### Paso a paso

1. Complete el campo **"Mis recursos provienen de las siguientes actividades"**, describiendo el origen de sus fondos.
2. Marque el checkbox **"Acepto la autorización de tratamiento de datos personales"** (obligatorio).
3. Marque el checkbox **"Acepto la declaración de origen de fondos"** (obligatorio).
4. Complete los datos de la firma: **Día**, **Mes**, **Año** y **Ciudad**. Puede usar el botón **"Usar fecha del servidor"** para que el sistema complete automáticamente el día, mes y año actuales — el propio formulario recomienda "Verificar que esta bien" después de usarlo. El botón **"Limpiar fecha"** borra el día, el mes y el año, pero no la Ciudad.

Debajo aparece una línea de texto tipo documento legal con sus datos ("En constancia de haber leído y acatado lo anterior firmo el presente documento a los [día] días del mes de [mes] de [año] en la ciudad de [ciudad]") y una línea marcada **"Firma Representante Legal"** — esta línea es solo una marca visual, **no es un campo donde usted firme digitalmente aquí**: la firma electrónica real ocurre después, por fuera de este formulario (ver [sección 13](#13-envío-final-del-formulario)).

### Errores comunes en esta sección

| Mensaje | Qué significa |
|---|---|
| "Debe aceptar la autorización de tratamiento de datos" | No marcó el primer checkbox obligatorio |
| "Debe aceptar la declaración de origen de fondos" | No marcó el segundo checkbox obligatorio |

### Cosas importantes a tener en cuenta

- El texto de autorización de tratamiento de datos cita la Ley 1581 de 2012 y el Decreto 1377 de 2013.

---

## 11. Guardado automático y cómo continuar más tarde

![Aviso de guardado automático](./contraparte/contraparte-06-guardado.png)

### Cómo funciona

**No necesita hacer nada especial para no perder su avance.** El sistema guarda lo que usted va escribiendo de dos formas, de manera automática:

1. **En su propio computador/navegador**, unos segundos después de que deja de escribir. Esto funciona incluso si en ese momento no tiene conexión a internet.
2. **En el servidor**, también de forma automática poco después, siempre que su formulario ya exista en el sistema.

En la barra inferior de navegación del formulario puede ver el estado de este guardado: **"Guardado localmente: {hora}"** o **"Sincronizado en la nube: {hora}"**. Espere a ver "Sincronizado en la nube" antes de cerrar la pestaña si hizo cambios recientes.

También existe un botón manual **"💾 Guardar Borrador"**, por si quiere forzar el guardado usted mismo en cualquier momento.

### Cómo continuar más tarde

Cierre la pestaña o el navegador con tranquilidad — el sistema detecta cuando usted va a cerrar o cambiar de pestaña y guarda su avance justo antes de que eso pase.

Para continuar, vuelva a ingresar con su código de petición y PIN (ver [sección 1](#1-cómo-ingresar-al-formulario)); el enlace del correo ya se usó la primera vez. El sistema recupera lo que ya había diligenciado: compara lo guardado en este dispositivo con lo guardado en el servidor y usa la versión más reciente.

Si solo recarga la página (sin cerrar la pestaña) y su sesión sigue abierta, el formulario vuelve donde estaba sin pedirle nada.

### Cosas importantes a tener en cuenta

- Lo guardado en su dispositivo es local a ese computador y ese navegador — si continúa desde otro equipo, use siempre su código de petición y PIN para que el sistema recupere su avance desde el servidor.

---

## 12. Si le devuelven el formulario para corregir

![Aviso de corrección requerida](./contraparte/contraparte-07-correccion.png)

### Cuándo aplica

Después de enviar su formulario, el equipo interno puede revisarlo y, si encuentra algo que debe corregirse o actualizarse, se lo devuelve con instrucciones específicas.

### Qué va a ver

Al volver a entrar, aparecerá un aviso en la parte superior del formulario:

- **"Formulario devuelto para corrección"**, seguido del texto que el área responsable escribió explicando qué debe corregir, y cuántos campos específicos requieren su atención (con un enlace directo **"Ir al primer campo →"**).
- Los campos puntuales que debe corregir aparecen marcados con un ícono **"✎"** y el texto **"Este campo requiere corrección"** justo debajo de cada uno.
- Secciones completas (como Junta Directiva, Accionistas, o las tablas de Referencias) también pueden quedar marcadas como pendientes de revisión.
- Los **documentos adjuntos** del Paso 1 también pueden aparecer marcados con **"Este campo requiere corrección"**: en ese caso hay que volver a cargar ese documento.

### Paso a paso

1. Entre con el enlace nuevo que le llega en el correo de corrección (o de actualización). Como el primero, sirve una sola vez; después entre con su código de petición y el PIN que recibió cuando se creó su acceso. El sistema lo lleva automáticamente al primer paso donde hay algo por corregir.
2. Corrija cada campo marcado. En cuanto usted cambie el valor de un campo marcado, el aviso de ese campo cambia automáticamente a **"✓ Corrección completada"** — no necesita confirmar nada aparte, el sistema lo detecta solo al comparar lo que usted escribió con lo que había antes.
3. Cuando ya no queden campos pendientes, el aviso superior cambia a **"Corrección completada — Todos los campos han sido corregidos. Puede proceder con el envío del formulario."**
4. Envíe el formulario de nuevo (ver [sección 13](#13-envío-final-del-formulario)).

### Cosas importantes a tener en cuenta

- Puede haber también una variante llamada **"Actualización habilitada"**, para los casos en que el área interna reabre el formulario para que actualice información en general (no por un error puntual). Si ve este aviso en vez del de corrección, aplica la misma lógica de campos marcados, y el formulario se vuelve a enviar igual que después de una corrección (ver [sección 13](#13-envío-final-del-formulario)).

---

## 13. Envío final del formulario

![Confirmación y Radicación](./contraparte/contraparte-08-radicar.png)

### Objetivo

Radicar formalmente el formulario diligenciado.

### Paso a paso

1. Al entrar al último paso (Declaraciones), aparece una ventana de confirmación obligatoria titulada **"Confirmación obligatoria antes de radicar"**, que cubre la pantalla y le advierte: *"A los correos electrónicos que usted le indicó al inicio del formulario se enviará automáticamente el formulario diligenciado junto con el Certificado SAGRILAFT para su firma electrónica"*, y que al radicar, *"los documentos se remitirán automáticamente para firma del representante legal indicado"*. Mientras no marque la confirmación, no puede usar los campos de ese paso. Tenga en cuenta que los destinatarios de esos correos los define el área que le envió el acceso; el correo que escribió en el Paso 2 no se usa como destino.
2. Debe marcar el checkbox **"He leído y entiendo este aviso, y confirmo que deseo continuar con la radicación del formulario."** — el botón de radicar permanece deshabilitado hasta que lo marque.
3. Haga clic en **"✅ Radicar Formulario"**. Mientras se procesa, el botón muestra **"⏳ Enviando..."**.

### Qué pasa después

Si todo está correcto, verá la pantalla **"¡Formulario Enviado!"**, con el mensaje: *"Su formulario ha sido recibido exitosamente. Se realizarán las validaciones correspondientes y será notificado del resultado, ya puede cerrar esta pestaña."*

Ahí también encontrará su **código de seguimiento**, un botón para **descargar el formulario diligenciado en PDF** y el botón **"Salir"**. Descargue el PDF antes de salir o de cerrar la pestaña: la descarga usa su sesión abierta. Si recarga la página mientras la sesión sigue abierta, vuelve a ver esta misma pantalla. Si la sesión ya terminó, el botón muestra *"Su sesión terminó, por eso no se puede descargar el PDF. Si lo necesita, solicítelo al área responsable."*

**Sobre la firma:** usted no firma dentro de este formulario, y la firma **no** empieza al radicar, aunque el aviso de confirmación lo diga así. Primero el equipo interno revisa el formulario. Si lo aprueba y lo envía a firma, al correo del representante legal (el que indicó el área que le envió el acceso) llega una solicitud de Zoho Sign para firmar electrónicamente el formulario y el Certificado SAGRILAFT, por fuera de este sitio. Si el equipo encuentra algo por corregir, se lo devuelve (ver [sección 12](#12-si-le-devuelven-el-formulario-para-corregir)).

Si el sistema encuentra algún campo o documento obligatorio faltante al intentar radicar, lo llevará automáticamente al primer paso donde falta algo, sin necesidad de que usted busque el error manualmente.

### Errores comunes en esta sección

| Mensaje | Qué significa | Qué hacer |
|---|---|---|
| "Su sesión terminó. Ingrese de nuevo con su código de petición y PIN; lo que guardó no se pierde." | La sesión venció o dejó de ser válida justo al intentar radicar | Ingrese de nuevo con código y PIN y vuelva a radicar |
| "⚠️ El acceso ha expirado. Solicite un nuevo enlace al área responsable." | El plazo del acceso venció | Contacte al área que le envió el acceso |
| "⚠️ El formulario no pudo enviarse: [detalle]" | Hay un problema específico con la información enviada | Revise el detalle del mensaje |
| "⚠️ Error al conectar con el servidor. Intente nuevamente." | Problema de conexión | Verifique su conexión e intente de nuevo |

---

## 14. Preguntas frecuentes y solución de problemas

**¿Puedo cerrar el formulario a la mitad y volver después?**
Sí. Ver [sección 11](#11-guardado-automático-y-cómo-continuar-más-tarde). Para volver, use su código de petición y PIN: el enlace del correo sirve una sola vez.

**El enlace del correo ya no me deja entrar, ¿qué hago?**
Es normal: el enlace sirve una sola vez. Ingrese con el código de petición y el PIN que vienen en el mismo correo.

**El formulario me sacó a la pantalla de ingreso, ¿perdí lo que llevaba?**
No. La sesión se cierra tras una hora sin actividad, al cabo de 12 horas o si le reenviaron el acceso con un PIN nuevo. Ingrese de nuevo con código y PIN: lo guardado sigue ahí.

**Subí un documento pero un campo no se llenó solo, ¿es normal?**
El sistema analiza los documentos con inteligencia artificial para autocompletar algunos campos, pero puede no lograrlo siempre. Si esto pasa, complete el campo manualmente.

**¿Por qué me aparece un aviso de "inconsistencia" en un campo si ya lo llené?**
Significa que lo que usted escribió no coincide exactamente con lo que el sistema leyó del documento que adjuntó. No le impide continuar, pero es recomendable revisar cuál de los dos datos es el correcto.

**¿Dónde firmo el documento?**
No se firma dentro de este formulario. Después de radicarlo, la firma electrónica se gestiona por correo electrónico, fuera de este sitio (ver [sección 13](#13-envío-final-del-formulario)).

**Se me perdió la conexión mientras subía un documento, ¿qué hago?**
El sistema le mostrará un mensaje de error bajo ese documento — simplemente vuelva a intentar la carga del mismo archivo.

**¿Qué significa que un campo diga "requiere corrección"?**
Que el área que revisó su formulario le pidió actualizar o corregir específicamente ese dato. Ver [sección 12](#12-si-le-devuelven-el-formulario-para-corregir).

**Un campo no aplica a mi caso, ¿lo dejo vacío?**
No. Escriba **"NA"** en ese campo, salvo en teléfonos, correos, Código ICA, Código CIIU y montos financieros, donde el sistema no admite "NA" (ver [sección 2](#2-cómo-está-organizado-el-formulario)).
