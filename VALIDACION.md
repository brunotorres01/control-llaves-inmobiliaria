# Validación de la versión 0.3

Fecha: 10 de diciembre de 2026.

Se ejecutaron 35 pruebas automáticas satisfactorias con Python 3.12, Flask 3.1.3, Waitress 3.0.2 y SQLite en Linux. Una prueba inicia el servidor Waitress real y completa por HTTP el alta del administrador, un préstamo directo desde el tablero, una devolución y la consulta del historial. Las restantes ejercitan las operaciones con bases temporales.

| Comprobación | Resultado |
| --- | --- |
| Renderizado de las pantallas principales | Correcto |
| Dos juegos independientes de una propiedad | Correcto |
| Entrega y recepción por distintos funcionarios | Correcto |
| Dos intentos simultáneos de prestar el mismo juego | Se guarda uno; el segundo se rechaza |
| Cinco clientes concurrentes prestando distintos juegos | Se guardan los cinco |
| Bloqueo de retiro o cambio de propiedad con préstamos abiertos | Correcto |
| Reutilización de número sin modificar el historial anterior | Correcto |
| Edición y retiro de un juego conservando datos históricos | Correcto |
| Préstamo sin selector cuando existe un solo juego | Correcto |
| Selección de juego y devolución desde la fila del tablero | Correcto |
| Cambio a un número libre con préstamos abiertos | Conserva el número histórico y muestra la ubicación actual al devolver |
| Intercambio de dos posiciones ocupadas | Requiere confirmar; se realiza en una transacción |
| Intercambio con una pantalla desactualizada | Se rechaza sin sobrescribir el cambio de otra persona |
| Edición de cantidades y controles de permiso | Correcto; no cambia cantidades prestadas |
| Protección de movimientos y auditoría ante modificación o borrado | Correcto |
| Permisos, usuario desactivado y protección CSRF | Correcto |
| Cierre de sesiones anteriores al cambiar contraseña | Correcto |
| Límite de intentos de acceso fallidos | Correcto |
| Filtros, exportación CSV y escape de contenido HTML | Correcto |
| Integridad del respaldo, persistencia y restauración con copia previa | Correcto |

También se comprobó la sintaxis del JavaScript y de los módulos Python. La herramienta de revisión del Excel reprodujo el conteo de 554 posiciones y 122 filas con dirección sin modificar el archivo original. No se importaron personas ni propiedades reales.

Pendiente: revisión visual e interacción en un navegador. El navegador conectado no pudo alcanzar el servidor del entorno; el ejecutable de navegador local tampoco estuvo disponible. Las comprobaciones de servidor y plantillas no equivalen a una prueba visual.

Pendiente: ejecutar los archivos BAT en Windows, comprobar compatibilidad en la PC Athlon de la oficina, medir respuesta con su trabajo habitual y probar la red cableada real. No se afirma un tiempo de respuesta medido en esas PCs.

Esta entrega no es una instalación de producción. La importación validada, HTTPS interno, inicio automático y almacenamiento externo de respaldos deben resolverse antes de sustituir la planilla en el trabajo diario.

El logo azul se incorporó desde el archivo WEBP proporcionado, conservando exactamente sus bytes. Se comprobó la migración de una base de esquema 1 a esquema 2: conserva el historial, crea un respaldo previo y añade los campos de tipo de documento y país del teléfono sin reescribir los datos anteriores.

Pruebas adicionales de la versión 0.3: ingreso por nombre normalizado, rechazo de nombres duplicados, perfil, cookie persistente por 30 días y reutilización después de reiniciar el servidor; acceso sin recordar, vencimiento y salida; validación de CI, CPF, RG, pasaporte y teléfonos uruguayos, brasileños e internacionales; mensajes específicos y detalle de auditoría con dirección; cantidad principal antes de agregar otro manojo; filtrado del servidor para la búsqueda automática.

También pasaron 23 casos unitarios de los validadores JavaScript con Node.js. Estos comprueban las reglas de validación del navegador, pero no equivalen a una revisión visual o de interacción. La búsqueda automática, la máscara al escribir y la presentación deben probarse en el navegador de Windows.
