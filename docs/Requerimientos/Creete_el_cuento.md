Cambios de los módulos:

Funcionales

Módulo 1: Panel inicial Dashboard

| Número | Requerimiento | Prioridad | Estado |
| ----- | ----- | ----- | ----- |
| RF-01 | El sistema debe mostrar un panel general con métricas clave: total de participantes activas, membresías por vencer (próximos 15 días), membresías vencidas, asistencia promedio, becas activas (y revocadas), e ingresos del mes desglosados en membresías y donaciones | Alta | Validado |
| RF-02 | El sistema debe mostrar un gráfico de ingresos de los últimos 6 meses diferenciado por membresías y donaciones en pesos chilenos (CLP) | Alta | Validado |
| RF-03 | El sistema debe mostrar una lista de membresías por vencer con el nombre del participante y los días restantes para poder enviarle una alerta por el correo registrado | Alta | Validado |

   
Módulo 2: Participantes

| Número | Requerimiento | Prioridad | Estado |
| ----- | ----- | ----- | ----- |
| RF-04 | El sistema debe permitir el registro de participantes mediante un formulario web capture: nombre completo, correo electrónico, teléfono, país, rol (mentora/ emprendedora/ becada/ red de psicólogos/ red de coaches) y descripción profesional. | Alta | Validado |
| RF-05 | El sistema debe validar automáticamente que el correo electrónico ingresado tenga un formato válido y que no esté duplicado en la base de datos.   | Alta | Validado |
| RF-06 | El sistema debe clasificar automáticamente al participante según el rol seleccionado durante el registro, asignándole al flujo de proceso correspondiente: mentora → validación de perfil por la coordinadora; emprendedora → pago directo de membresía; becada → evaluación de beca; red de psicólogos → validación de perfil por la coordinadora; red de coaches → validación de perfil por la coordinadora | Media | Validado |
| RF-07 | El sistema debe permitir la carga obligatoria u opcional de una carta de compromiso en formato PNG, JPG, DOC, DOCX (máximo 200MB por archivo) durante el registro o posteriormente desde el listado de participantes | Media | Validado |
| RF-08 | El sistema debe mostrar en el listado de participantes un botón “Ver carta de compromiso” si ya fue subida, o “Subir carta de compromiso” si aún no existe. | Media | Validado |
| RF-09 | El sistema debe permitir filtrar el listado de participantes por nombre/correo y por rol | Media | Validado |

Módulo 3: Pagos

| Número | Requerimiento | Prioridad | Estado |
| ----- | ----- | ----- | ----- |
| RF-10 | El sistema debe registrar automáticamente  la fecha de inicio de la membresía al confirmar el pago y calcular la fecha de vencimiento  | Alta | Validado |
| RF-11 | El sistema debe generar una alerta automáticamente cuando faltan 15 días o menos para el vencimiento de una membresía, mostrando un aviso en el panel. | Alta | Validado |
| RF-12 | El sistema debe permitir el registro de pago de cada participante con los siguientes estados: Pendiente, Al día, Por vencer, Vencida y Becada (exenta) | Alta | Validado |
| RF-13 | El sistema debe permitir registrar manualmente un pago o donación cuando se realiza por transferencia bancaria, subiendo el comprobante como evidencia | Alta | Validado |
| RF-14 | El sistema debe generar un historial de pagos por participante, mostrando fecha, monto, método de pago y comprobante asociado | Alta  | Validado |
| RF-15 | El sistema debe permitir registrar donaciones de forma independiente a las membresías, con su propio comprobante y monto | Alta | Validado |
| RF-16 | El sistema debe mostrar botones diferenciados: “Registrar pago”, “Registrar donación” e “Historial financiero” | Media | Validado |

Módulo 4: Asistencia

| Número | Requerimiento | Prioridad | Estado |
| ----- | ----- | ----- | ----- |
| RF-17 | El sistema debe permitir marcar la asistencia de participantes de las actividades (talleres, mentorías, charlas, coaching) mediante una matriz visual que indica ✓ (asistió) y ✗ (no asistió) | Alta | Validado |
| RF-18 | El sistema debe permitir crear nuevas actividades indicando: nombre, fecha, tipo (talleres, mentorías, charlas, coaching) y modalidad (online/presencial) | Alta | Validado |
| RF-19 | El sistema debe mostrar un filtro para visualizar las últimas actividades registradas | Media | Validado |
| RF-20 | El sistema debe calcular automáticamente el porcentaje de asistencia de cada participante. | Alto | Validado |
| RF-21 | El sistema debe permitir exportar la matriz de asistencia en formato CSV. | Media | Validado |
| RF-22 | El sistema debe mostrar un módulo con las métricas: total de actividades registradas y asistencia promedio general. | Media | Validado |

Módulo 5: Becas

| Número | Requerimiento | Prioridad | Estado |
| ----- | ----- | ----- | ----- |
| RF-23 | El sistema debe diferenciar claramente entre participantes becadas y no becadas, mostrando un indicador visual (badge/etiqueta) en el perfil y listados. | Alta | Validado |
| RF-24 | El sistema debe permitir otorgar o quitar el beneficio de beca a una participante, dejando constancia de la justificación, fecha inicial y período de validez. | Alta  | Validado |
| RF-25 | El sistema debe soportar dos tipos de asignación de beca y con período definido (calcula asistencia solo dentro de la vigencia) | Alta | Validado |
| RF-26 | El sistema debe mostrar en la tabla de becadas los datos principales: nombre de la participante, modalidad de asignación, período de vigencia (fecha de inicio y fin) junto con su porcentaje de asistencia | Alta | Validado |
| RF-27 | El sistema debe mostrar los estados de la becada: Activa, Inactiva (revocada o con vigencia terminada) y Sin información (ausencia de registros de asistencia en la etapa correspondiente). | Media | Validado |
| RF-28 | El sistema debe permitir renovar o revocar la beca directamente mediante botones de acción ubicados en la tabla de becadas. | Media | Validado |

Módulo 6: Seguimiento 

| Número | Requerimiento | Prioridad | Estado |
| ----- | ----- | ----- | ----- |
| RF-29 | El sistema debe mostrar una sección de monitoreo que incluya indicadores clave: porcentaje global de asistencia, número de integrantes en condición crítica (asistencia menor al 50%) y total de integrantes con desempeño excelente (asistencia igual o superior al 80%). | Alta | Validado |
| RF-30 | El sistema debe mostrar una tabla por participante que incluya: rol,estado actual, actividades marcadas, asistencia global (barra de progreso) y nivel del desempeño (En riesgo, Regular u Óptimo). | Alta | Validado |
| RF-31 | El sistema debe brindar la posibilidad de aplicar filtros en la tabla de seguimiento según el rol asignado. | Media | Validado |

Módulo 7: Reportes

| Número | Requerimiento | Prioridad | Estado |
| ----- | ----- | ----- | ----- |
| RF-32 | El sistema debe mostrar un resumen rápido con indicadores clave del mes: participantes registradas (y activas), ingresos del mes (membresías \+ donaciones), asistencia promedio y membresías vencidas. | Alta | Validado |
| RF-33 | El sistema debe integrar un botón para abrir el informe detallado en Data Studio, donde se consultan gráficos, cruces y exportaciones avanzadas, que son partes de los indicadores | Media | Validado |

Módulo 8: Historial

| Número | Requerimiento | Prioridad | Estado |
| ----- | ----- | ----- | ----- |
| RF-34 | El sistema debe registrar cronológicamente todas las acciones realizadas por el equipo (subida de documentos, registros de pago, asignaciones, etc.) | Alta | Validado |
| RF-35 | El sistema debe mostrar métricas de acciones registradas (total y del día actual) | Media | Validado |
| RF-36 | El sistema debe permitir filtrar por tipo de acción y buscar en el detalle (nombre, monto, motivo). | Media | Validado |
| RF-37 | El sistema debe permitir exportar el historial en formato CSV | Media | Validado |
| RF-38 | Cada acción registrada debe tener un botón para descargar el respaldo asociado (comprobante, carta, etc.) | Alta | Validado |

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


