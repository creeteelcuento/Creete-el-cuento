Funcionales

Funcionales

| Módulo 1: Panel inicial \- Dashboard |  |  |  |
| :---: | ----- | ----- | ----- |
| **Número** | **Requerimiento** | **Prioridad** | **Estado** |
| RF-01 | El sistema debe mostrar un panel general una bienvenida del “usuario verificado” con su nombre vinculado. Se mostrará también con métricas clave: total de participantes activas, membresías por vencer (próximos 15 días), membresías vencidas, asistencia promedio del año, becas activas (y revocadas), e ingresos del mes desglosados en membresías y donaciones | Alta | Validado |
| RF-02 | El sistema debe mostrar un gráfico de ingresos de los últimos 6 meses diferenciado por membresías y donaciones en pesos chilenos (CLP) con valores específicos por mes | Alta | Validado |
| RF-03 | El sistema debe mostrar las membresías por vencer (con 15 días o menos) y las vencidas, con nombre y estado claro. El botón “Enviar recordatorio” envía a las próximas a vencer el aviso habitual y a las vencidas el mensaje: “Ya está vencida su membresía. Si no se contacta con la comunidad, será eliminada.” | Alta | Validado |
| RF-04 | El sistema debe mostrar las becas con término dentro de los próximos 15 días y las vencidas. Las becas revocadas conservan su estado y se identifican como revocadas, mostrando el plazo original restante cuando corresponda. Para una beca vencida sin membresía posterior, el aviso por correo debe decir únicamente: “Ya está vencida su beca. Si usted gusta, puede integrarse pagando una membresía. Contacte con la comunidad.” | Media | Validado |

| Módulo 2: Registro |  |  |  |
| :---: | ----- | ----- | ----- |
| **Número** | **Requerimiento** | **Prioridad** | **Estado** |
| RF-05 | El sistema debe mostrar un header con métricas del módulo: total de participantes registradas, cantidad de mentoras registradas. |  |  |
| RF-06 | El sistema debe permitir el registro de participantes mediante un formulario web que capture: nombre completo, correo electrónico, teléfono, país, rol (mentora/ emprendedora/ becada/ red de psicólogos/ red de coaches) y descripción profesional. | Alta | Validado |
| RF-07 | El sistema debe validar automáticamente que el correo electrónico ingresado tenga un formato válido y que no esté duplicado en la base de datos. Mostrando un mensaje informativo al usuario | Alta | Validado |
| RF-08 | El sistema debe clasificar automáticamente al participante según el rol seleccionado durante el registro, asignándole al flujo de proceso correspondiente: mentora → validación de perfil por la coordinadora; emprendedora → pago directo de membresía; becada → evaluación de beca; red de psicólogos → validación de perfil por la coordinadora; red de coaches → validación de perfil por la coordinadora | Media | Validado |
| RF-09 | El sistema debe permitir la carga obligatoria u opcional de una carta de compromiso en formato PNG, JPG, DOC, DOCX (máximo 200MB por archivo) durante el registro o posteriormente desde el listado de participantes que se encuentra en el módulo de participantes | Media | Validado |
| RF-10 | El sistema debe permitir guardar la participante con un botón “Guardar participante” que valide los campos obligatorios | Media | Validado |

| Módulo 3: Participantes |  |  |  |
| :---: | ----- | ----- | ----- |
| **Número** | **Requerimiento** | **Prioridad** | **Estado** |
| RF-11 | El sistema debe mostrar un header con métricas del módulo: total de participantes registradas, participantes activas, membresías por vencer y cartas de compromiso pendientes. | Media | Validado |
| RF-12 | El sistema debe mostrar las participantes en formato de tarjetas individuales, donde cada tarjeta muestre: nombre completo, rol, botones "Editar" y "Eliminar", estado, correo electrónico, teléfono, país y fechas de inicio y vencimiento de membresía o beca. Participantes con beca inactiva en el rol Becada o membresía vencida conservan su rol, muestran la etiqueta "Inactiva" y una tarjeta gris. Un registro histórico de beca no debe inactivar a quien cambió a otro rol y tiene una membresía vigente. También se muestra el motivo de beca o revocación (si aplica) y la descripción profesional | Alta | Validado |
| RF-13 | El sistema debe mostrar una alerta visual roja en la fecha de vencimiento cuando falten 15 días o menos, y mantenerla para vencimientos ya pasados | Alta | Validado |
| RF-14 | El sistema debe permitir buscar participantes por nombre o correo electrónico mediante un campo de búsqueda.  | Media | Validado |
| RF-15 | El sistema debe permitir filtrar las participantes por rol mediante un selector desplegable | Media | Validado |
| RF-16 | El sistema debe permitir exportar el listado de participantes en formato CSV mediante un botón "Exportar CSV" | Alta | Validado |
| RF-17 | El sistema debe permitir editar los datos de una participante mediante un modal que precargue todos los campos actuales, con opción de reemplazar la carta de compromiso si ya existe (mostrando "Archivo actual: Carta de compromiso" y campo "Reemplazar carta (opcional)"  | Alta | Validado |
| RF-18 | El sistema debe permitir eliminar una participante mediante el botón "Eliminar" en su tarjeta, con confirmación previa. Al eliminarla, los pagos y las marcas de asistencia históricas se conservan sin mantenerla en los listados activos | Alta | Validado |
| RF-19 | El sistema debe mostrar un botón "Ver carta de compromiso" en cada tarjeta si el documento ya fue subido | Media | Validado |

| Módulo 4: Pagos |  |  |  |
| :---: | ----- | ----- | ----- |
| **Número** | **Requerimiento** | **Prioridad** | **Estado** |
| RF-20 | El sistema debe registrar automáticamente  la fecha de inicio de la membresía al confirmar el pago y calcular la fecha de vencimiento  | Alta | Validado |
| RF-21 | El sistema debe generar una alerta automáticamente cuando faltan 15 días o menos para el vencimiento de una membresía, mostrando un aviso en el panel. | Alta | Validado |
| RF-22 | El sistema debe mostrar el estado de pago de cada participante: Pendiente, Pagado, Por vencer, Vencido o Becado (exento). Si una beca formal terminó y no existe una membresía posterior, debe mostrar su período y estado Vencido. Si la participante cambia a otro rol, el estado y las fechas deben corresponder a su membresía actual, sin aplicar exenciones ni vencimientos de la beca histórica | Alta | Validado |
| RF-23 | El sistema debe permitir registrar manualmente un pago mediante un modal que capture: participante (con rol), monto, método de pago (Transferencia), fecha de pago, duración de la membresía (meses), y comprobante (PNG, JPG, PDF, máximo 200MB  | Alta | Validado |
| RF-24 | El sistema debe permitir registrar donaciones mediante un modal que capture: nombre del donante/institución, monto donado, fecha de donación, y comprobante opcional (PNG, JPG, PDF, máximo 200MB)  | Alta  | Validado |
| RF-25 | El sistema debe mostrar un header con métricas: ingresos del mes y donaciones del mes separados | Alta | Validado |
| RF-26 | El sistema debe mostrar botones diferenciados: “Registrar pago”, “Registrar donación”, “Historial financiero” y “Exportar CSV” con los movimientos de pagos y donaciones | Media | Validado |
| RF-27 | El sistema debe mostrar un header con métricas: ingresos del mes y donaciones del mes separados | Media | Validado |
| RF-28 | El sistema debe mostrar una nota informativa sobre el aviso de vencimiento en el panel cuando falten 15 días o menos | Media | Validado |

| Módulo 5: Asistencias |  |  |  |
| :---: | ----- | ----- | ----- |
| **Número** | **Requerimiento** | **Prioridad** | **Estado** |
| RF-29 | El sistema debe mostrar un header con métricas: total de actividades registradas y asistencia del período  | Media | Validado |
| RF-30 | El sistema debe permitir crear nuevas actividades indicando: nombre, fecha, tipo (talleres, mentorías, charlas, coaching) y modalidad (online/presencial) | Alta | Validado |
| RF-31 | El sistema debe permitir eliminar una actividad mediante un botón "Eliminar actividad", que se elimina la asistencia registrada de dicha actividad | Validado | Validado |
| RF-32 | El sistema debe permitir marcar la asistencia de participantes de las actividades (talleres, mentorías, charlas, coaching) mediante una matriz visual que indica ✓ (asistió) y ✗ (no asistió) | Alta | Validado |
| RF-33 | El sistema debe mostrar una nota informativa: "Los círculos grises” indican actividades anteriores al ingreso de la participante y no se pueden marcar  | Media | Validado |
| RF-34 | El sistema debe permitir filtrar por cantidad de actividades (ej: "Últimas 4 actividades") y por el periodo (ej: “2026”) | Alta | Validado |
| RF-35 | El sistema debe calcular automáticamente el porcentaje de asistencia de cada participante. | Alto | Validado |
| RF-36 | El sistema debe permitir exportar la matriz de asistencia en un archivo Excel formateado mediante un botón dorado con la etiqueta “Exportar CSV”. | Media | Validado |

| Módulo 6: Becas |  |  |  |
| :---: | ----- | ----- | ----- |
| **Número** | **Requerimiento** | **Prioridad** | **Estado** |
| RF-37 | El sistema debe mostrar un header con métricas: becas activas e inactivas  | Media | Validado |
| RF-38 | El sistema debe permitir asignar una nueva beca mediante un panel lateral que capture: participante (selector), motivo, vigencia (fecha inicio y término) junto con su porcentaje de asistencia | Alta | Validado |
| RF-39 | El sistema debe permitir revocar una beca directamente desde el botón "Revocar" en la tabla  | Alta  | Validado |
| RF-40 | El sistema debe mostrar los estados de beca: Activa (Beca vigente), Inactiva (revocada o con vigencia terminada), y Sin datos (sin asistencias marcadas para el período)  | Media | Validado |
| RF-41 | El sistema debe mostrar en la tabla de becadas los datos principales: nombre de la participante, modalidad de asignación, período de vigencia (fecha de inicio y fin) junto con su porcentaje de asistencia | Alta | Validado |
| RF-42 | El sistema debe mostrar los estados de la becada: Activa, Inactiva (revocada o con vigencia terminada) y Sin información (ausencia de registros de asistencia en la etapa correspondiente). | Media | Validado |

| Módulo 7: Seguimiento |  |  |  |
| :---: | ----- | ----- | ----- |
| **Número** | **Requerimiento** | **Prioridad** | **Estado** |
| RF-43 | El sistema debe mostrar un header con métricas del período actual: asistencia promedio (ej: "Asistencia promedio · 2026"), cantidad de participantes en riesgo (\<50%), y cantidad de participantes óptimas (≥80%)  | Media | Validado |
| RF-44 | El sistema debe mostrar una tabla por participante que incluya: rol,estado actual, actividades marcadas, asistencia global (barra de progreso) y nivel del desempeño (En riesgo, Regular u Óptimo). | Alta | Validado |
| RF-45 | El sistema debe brindar la posibilidad de aplicar filtros en la tabla de seguimiento según el rol asignado. | Media | Validado |

| Módulo 8: Reportes |  |  |  |
| :---: | ----- | ----- | ----- |
| **Número** | **Requerimiento** | **Prioridad** | **Estado** |
| RF-46 | El sistema debe mostrar un resumen rápido con indicadores clave del mes: participantes registradas (y activas), ingresos del mes (membresías \+ donaciones), asistencia promedio y membresías vencidas. | Alta | Validado |
| RF-47 | El sistema debe integrar un botón para abrir el informe detallado en Data Studio, donde se consultan gráficos, cruces y exportaciones avanzadas, que son parte de los indicadores que generan mayor impacto | Media | Validado |

| Módulo 9: Historial |  |  |  |
| :---: | ----- | ----- | ----- |
| **Número** | **Requerimiento** | **Prioridad** | **Estado** |
| RF-48 | El sistema debe registrar cronológicamente todas las acciones realizadas por el equipo (subida de documentos, registros de pago, asignaciones, etc.) | Alta | Validado |
| RF-49 | El sistema debe mostrar métricas de acciones registradas (total y del día actual) | Media | Validado |
| RF-50 | El sistema debe permitir filtrar por tipo de acción y buscar en el detalle (nombre, monto, motivo), mediante un campo de búsqueda | Media | Validado |
| RF-51 | El sistema debe permitir exportar el historial en formato CSV | Media | Validado |
| RF-52 | Cada acción registrada debe mostrar: hora, tipo de acción (badge con color según tipo), descripción detallada, responsable ("Realizado por: \[nombre\]" o "Responsable no registrado"), y estado del archivo ("Sin archivo" o botón "Preparar descarga"  | Alta | Validado |
| RF-53 | El sistema debe registrar los siguientes tipos de acciones: Registro de participante, Actualización de participante, Eliminación de participante, Registro de pago, Eliminación de actividad, Subida de Carta de Compromiso | Alta | Validado |
| RF-54 | Al eliminar una participante, el sistema debe conservar los pagos y las marcas de asistencia históricas y registrar la acción en el historial | Alta | Validado |

Requerimientos no funcionales

| Número | Requerimiento | Categoría | Estado |
| ----- | ----- | ----- | ----- |
| RNF-01 | La interfaz de usuario debe ser simple e intuitiva, con botones visibles, formularios claros y navegación consistente, sin requerir conocimientos técnicos avanzados. | Usabilidad | Validado |
| RNF-02 | El sistema debe ejecutarse en navegador web, siendo accesible desde cualquier dispositivo con conexión a internet. | Compatibilidad / Accesibilidad | Validado |
| RNF-03 | El sistema debe permitir agregar nuevos participantes sin afectar el rendimiento, manteniendo tiempos de respuesta inmediatos. | Escalabilidad / Accesibilidad | Validado |
| RNF-04 | El sistema debe utilizar la paleta de colores corporativa de Créete el Cuento: tonos pasteles en amarillo, dorados, blancos y negro como colores principales, con tipografía legible y diseño coherente con la identidad visual de la marca. | Diseño / Identidad | Validado |
| RNF-05 | El sistema debe permitir la carga de archivos en formatos PNG, JPG, PDF, DOC, DOCX con un tamaño máximo de 200MB por archivo. | Capacidad | Validado |
| RNF-06 | El sistema debe registrar un historial de acciones que permita saber quién realizó cada cambio, qué modificó y cuándo, para garantizar trazabilidad, con opción de descargar respaldos. | Trazabilidad | Validado |
| RNF-07 | El sistema debe manejar montos en pesos chilenos (CLP) con formato de miles. | Localización | Validado |
| RNF-08 | El sistema debe soportar la exportación de datos en formato CSV para los módulos de asistencia e historial | Interoperabilidad | Validado |
| RNF-09 | El sistema debe integrar visualizaciones externas mediante Google Data Studio para reportes avanzados. | Integración | Validado |

