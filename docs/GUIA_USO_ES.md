# Control de llaves — versión de prueba 0.3

Versión simplificada del sistema web interno para Inmobiliaria Berrutti, con el logo original proporcionado. Esta entrega sirve para probar el circuito de trabajo con datos ficticios. No está instalada en las computadoras de la oficina y todavía no importa los datos reales del Excel.

## Actualizar desde las versiones 0.1 o 0.2

Generá un respaldo desde Administración y cerrá el servidor. Copiá los archivos de esta versión sobre la carpeta anterior, incluyendo `templates` y `static`. Conservá completas las carpetas `data` y `.venv`; este ZIP no las incluye. La base se actualiza automáticamente sin borrar registros. Antes de esa actualización se guarda una copia de seguridad local. Los documentos y teléfonos anteriores se conservan tal como estaban; no se vuelven a validar ni se cambian. Volvé a abrir `INICIAR_PRUEBA.bat` y actualizá la página del navegador con `Ctrl+F5`.

## Cambios de esta versión

- Logo original centrado arriba y navegación debajo.
- Acceso con **nombre y contraseña**, sin pedir un usuario adicional. No se permiten nombres repetidos al crear accesos nuevos; se puede agregar el apellido. El administrador puede corregir nombres de accesos existentes.
- **Mi perfil**, **Cambiar mi contraseña** y **Salir** se muestran como botones visibles. Los botones principales tienen al menos 48 píxeles de alto, estados de foco y respuesta al pasar el puntero.
- Cantidad de llaves primero; después se elige si hay un segundo manojo y cuántas llaves contiene.
- Búsqueda automática en Tablero, Prestadas e Historial, con una pausa de 280 ms. Mantiene el foco del campo y descarta las respuestas de búsquedas anteriores.
- Avisos simples y concretos para números repetidos y llaves ya prestadas.
- Los detalles de administración muestran la dirección y el número de la llave. Los detalles antiguos con referencias numéricas se presentan con su propiedad cuando puede identificarse, sin modificar la auditoría guardada.

## Documentos y teléfonos

Al prestar una llave se elige el tipo de documento y el país del teléfono. La validación funciona en el navegador y también en el servidor; si hay un error, el formulario conserva lo escrito.

| Dato | Validación y formato |
| --- | --- |
| Cédula uruguaya | Formato `X.XXX.XXX-X` y dígito verificador. Admite números antiguos más cortos y los completa con cero inicial. |
| CPF / CIN de Brasil | Once dígitos, cálculo de sus dos verificadores y formato `XXX.XXX.XXX-XX`. |
| RG de Brasil | Revisión básica de números y posible X. El formato y el verificador varían según el estado; no se aplica la regla del CPF. |
| Pasaporte | De 5 a 20 letras o números, con al menos un número. |
| Otro documento | De 2 a 30 caracteres, permitiendo letras, números y separadores habituales. |
| Uruguay | Celular o teléfono fijo. Acepta `099 123 456`, `4622 1234` y formatos con `+598`. Se guarda con prefijo internacional. |
| Brasil | DDD y número móvil o fijo; acepta también `+55`. Se guarda con DDD y prefijo. |
| Otro país | Prefijo internacional con `+` y de 8 a 15 dígitos en total. |

Estas comprobaciones revisan formato y verificadores, no consultan si el documento fue emitido ni si el teléfono pertenece a una persona. No envían esos datos a servicios externos.

Referencias de las reglas: [cédula uruguaya, implementación original de ci_uy](https://github.com/picandocodigo/ci_uy), [CPF, Tesouro Nacional, sección IV](https://cdn.tesouro.gov.br/sistemas-internos/apex/producao/sistemas/thot/arquivos/publicacoes/31906_1049829/Protocolo_arrecadacao_GRU.pdf?v=3983), [numeración uruguaya, URSEC](https://www.gub.uy/unidad-reguladora-servicios-comunicaciones/institucional/preguntas-frecuentes/realizo-consulta-base-numeros-del-registro-nacional-llame-previo-campana), [numeración móvil de Brasil, Anatel](https://www.anatel.gov.br/Portal/verificaDocumentos/documento.asp?documentoPath=344143.pdf&filtro=1&numeroPublicacao=344143&pub=original).

## Primer paso: probar en tu computadora

1. Extraé el ZIP completo en una carpeta, por ejemplo `Documentos\ControlLlaves`. No ejecutes los archivos dentro del ZIP.
2. Necesitás Python de 64 bits, versión 3.11 o posterior. Si no lo tenés, descargalo del [sitio oficial](https://www.python.org/downloads/windows/) y habilitá su instalación en PATH. La versión se comprueba en la preparación.
3. Abrí **PREPARAR.bat** una sola vez. Este paso usa Internet para descargar Flask, Waitress y sus dependencias de PyPI.
4. Abrí **INICIAR_PRUEBA.bat**. Se abrirá el navegador en `http://127.0.0.1:8080`. Si no se abre automáticamente, escribí esa dirección.
5. Elegí un nombre para entrar y una contraseña de al menos 10 caracteres. Ya no hay un segundo campo de usuario. Si actualizaste una versión anterior, entrá con el nombre que figura en Administración, no con el usuario anterior.
6. Dejá abierta la ventana del sistema mientras lo usás. Para detenerlo, presioná `Ctrl+C` en esa ventana.

La prueba tiene seis propiedades ficticias. Los cambios se guardan al cerrar y volver a abrir. El programa y los recursos de las pantallas funcionan sin Internet después de la preparación.

## Prueba sugerida de cinco minutos

1. En el tablero, buscá el **número 7**. Tiene dos juegos, con tres llaves cada uno.
2. Desde esa fila pulsá **Prestar llave**. Elegí el juego y completá nombre, documento y teléfono. La observación es opcional y está plegada.
3. El sistema vuelve al tablero y muestra **1 de 2 disponibles**. La fila tiene acciones directas **Prestar llave**, **Devolver**, **Editar** y **Mover**, según el estado y los permisos.
4. En la misma fila del tablero pulsá **Devolver** y confirmá. La selección de juego aparece solo cuando hay varios pendientes de devolución.
5. En **Historial**, comprobá la salida, devolución, funcionarios y observaciones.
6. En **Administración → Administrar usuarios**, creá un funcionario de prueba. Podrá consultar, entregar y recibir, pero no modificar propiedades ni usuarios.
7. Como administrador, usá **Mover** para pasar una llave a otro número. Si ese lugar está ocupado, se muestran las dos direcciones antes de confirmar el intercambio. Después podés probar **Editar → Retirar esta llave del tablero** cuando todos sus juegos estén devueltos. El historial anterior se conserva.

## Qué incluye

| Función | Comportamiento |
| --- | --- |
| Tablero | Número, dirección, estado y acciones directas. Búsqueda mientras se escribe y páginas de 25 filas. |
| Mover | Cambio de posición e intercambio de dos números con confirmación. También permite mover una propiedad con préstamos abiertos: el historial guarda la posición original y la devolución usa la actual. |
| Juegos | Una propiedad puede tener varios juegos, cada uno con su nombre y cantidad de piezas. La cantidad de piezas puede quedar sin confirmar. |
| Entrega | Un préstamo por juego, con nombre, documento, teléfono, observaciones, funcionario y fecha/hora. |
| Devolución | Funcionario que recibe, fecha/hora y observaciones propias de la devolución. |
| Historial | Búsqueda por número, dirección, nombre o documento y filtros por fecha de salida. Conserva los datos de la propiedad y del juego tal como estaban al entregar. |
| Altas y bajas | Agregar, editar y retirar propiedades o juegos. Las bajas conservan los registros y se bloquean si hay préstamos abiertos. |
| Usuarios | Administrador y funcionario, creación, desactivación y cambio de contraseña propia. |
| Auditoría | Registra entregas, devoluciones, altas, bajas, ediciones, usuarios y respaldos. |
| Exportación | El administrador puede descargar el historial filtrado como CSV para abrirlo en Excel. |
| Respaldos | Copia al iniciar y cada 24 horas mientras el servidor siga abierto; también se puede crear y descargar un respaldo manual. |

Las listas muestran el estado al cargar la página. Usá **Actualizar** para consultar los cambios de otra computadora. El servidor vuelve a comprobar la disponibilidad al guardar: no permite prestar dos veces el mismo juego, aunque otra pantalla haya quedado desactualizada.

## Arquitectura elegida

- Python + Flask para la aplicación y Waitress como servidor compatible con Windows.
- SQLite para la base de datos, guardada localmente en el SSD de la PC central.
- HTML servido desde el servidor, CSS local y una pequeña cantidad de JavaScript. No usa servicios, tipografías ni bibliotecas visuales externas.
- Cada PC utiliza el navegador; las consultas y escrituras de la base se hacen en la PC central. El archivo SQLite no se comparte en una carpeta de red.
- Los formularios tienen protección CSRF, las contraseñas se guardan mediante un hash scrypt y los permisos se comprueban en el servidor.
- El acceso normal usa una cookie de sesión y vence a las ocho horas como máximo. La opción **Mantener sesión abierta en esta PC** guarda el acceso por 30 días, incluso al cerrar el navegador o reiniciar el servidor. Funciona en el mismo navegador mientras conserve sus cookies. **Salir**, desactivar/reactivar la cuenta o cambiar su contraseña anula el acceso correspondiente. El servidor debe estar iniciado para abrir el sistema.

Esta configuración apunta a la PC informada —Athlon II X2, 4 GB de RAM y SSD— y unas cinco PCs cliente. Falta medir el comportamiento en esos equipos con la carga habitual de oficina. No se comprobó todavía el instalador de Python ni los archivos BAT en el Windows real.

Referencias técnicas: [Waitress en Windows](https://flask.palletsprojects.com/en/stable/deploying/waitress/) y [SQLite como base del servidor de una aplicación](https://www.sqlite.org/whentouse.html).

## Segunda etapa: revisar la migración del Excel

Incluimos `revisar_excel.py`, que lee la estructura sin modificar ni importar el archivo:

```powershell
.venv\Scripts\python.exe revisar_excel.py "C:\ruta\Planilla LLAVES.xlsx"
```

La revisión cuenta posiciones, direcciones, cantidades ambiguas y registros incompletos del control. No muestra los datos personales del historial.

Para la migración definitiva hay que confirmar las cantidades vacías, las anotaciones como `1 +3`, las piezas por juego cuando dice `2 juegos` y las filas históricas sin número. Los teléfonos y documentos se tratarán como texto. Las direcciones antiguas vinculadas por fórmula deben revisarse antes de asociarlas a una propiedad. Un campo «Recibe» vacío no se interpretará por sí solo como préstamo pendiente.

La importación del tablero y del historial antiguo, con una vista previa para revisar incidencias, queda para la siguiente versión. El Excel original no se altera ni se incluye en este paquete.

## Tercera etapa: prueba en las cinco PCs

Después de validar el circuito local:

1. Instalá y prepará el sistema solo en la PC central, en su SSD. Elegí una carpeta con permisos para el usuario que lo ejecutará.
2. Cerrá la prueba local. Abrí **INICIAR_RED.bat**. Este modo usa una carpeta separada y una base inicialmente vacía; los datos ficticios no se mezclan con ella.
3. Desde la PC central, abrí `http://127.0.0.1:8080` y creá el administrador. El alta inicial solo se permite desde la propia central.
4. Configurá una dirección IP fija o una reserva DHCP y permití la aplicación en el firewall únicamente para la red privada de la oficina. No es necesario abrir puertos del router hacia Internet.
5. En las otras PCs usá `http://IP-DE-LA-CENTRAL:8080` y creá un acceso directo. Cada funcionario entra con su nombre y contraseña.
6. Probá consultas, entregas y devoluciones simultáneas; comprobá la respuesta cuando otra PC ya prestó el mismo juego.

Esta es una entrega para pruebas. Antes del uso con cédulas y teléfonos reales en la red, falta configurar HTTPS interno, el inicio automático del servidor, la importación validada, el destino externo de los respaldos y una prueba de recuperación en la PC central. La prueba local usa HTTP.

## Dónde guarda la información

| Modo | Base | Respaldos |
| --- | --- | --- |
| Prueba ficticia | `data/demo/llaves.sqlite3` | `data/demo/backups/` |
| Base sin ejemplos para probar la red | `data/real/llaves.sqlite3` | `data/real/backups/` |

El paquete no contiene bases creadas durante el desarrollo ni contraseñas de prueba. Las carpetas se crean al iniciar. No borres ni reemplaces la carpeta de datos durante una actualización. No copies únicamente el archivo de una base abierta: usá la función de respaldo, que genera una copia consistente.

El respaldo guardado en el mismo disco ayuda a recuperar errores, pero también hay que conservar una copia en otro dispositivo o ubicación. El sistema genera respaldos; no configura por sí solo una sincronización externa ni borra respaldos antiguos.

### Restaurar un respaldo

Con el servidor detenido, desde la carpeta del proyecto:

```powershell
.venv\Scripts\python.exe restaurar_respaldo.py "C:\ruta\llaves-respaldo.sqlite3" --data data/demo
```

Elegí `data/real` solo para una base de ese mismo modo. La herramienta comprueba integridad y versión, pide escribir `RESTAURAR`, guarda una copia previa si ya hay una base y cierra las sesiones anteriores. Después reiniciá el sistema y verificá el historial.

### Recuperar una contraseña olvidada

Con el servidor detenido y acceso local a la carpeta de datos:

```powershell
.venv\Scripts\python.exe recuperar_usuario.py --data data/demo --nombre "Nombre Apellido"
```

La contraseña se pide de forma oculta. No se pasa como argumento ni se imprime. La recuperación queda registrada y se conserva un respaldo previo.

## Para continuar desarrollando

La estructura principal es `app.py`, `run.py`, `templates/` y `static/`. La versión de esquema 2 agrega el tipo de documento y el país del teléfono. La migración conserva los registros y el historial anteriores. La interfaz permite hacer todas las operaciones principales sin depender de JavaScript; este agrega búsqueda al escribir, validación inmediata, campos dinámicos y bloqueo visual del doble clic. Sin JavaScript, el botón Buscar permanece disponible y todas las validaciones de documentos y teléfonos siguen aplicándose en el servidor.

En Linux/macOS, crear un entorno virtual e instalar `requirements.txt`, y después:

```bash
python run.py --demo
python -m unittest discover -s tests -v
```

Las pruebas comprueban el circuito de dos juegos, entregas concurrentes, devolución por otro funcionario, historial inalterable, reutilización de posiciones, permisos, protección CSRF, exportación, persistencia y respaldos. No sustituyen la prueba de rendimiento y uso en las PCs reales. La revisión visual en un navegador quedó pendiente porque los navegadores conectados no alcanzaron el servidor del entorno de desarrollo.
