# Control de llaves de propiedades

Sistema web para registrar préstamos y devoluciones de llaves en una inmobiliaria, reemplazando el control en planillas Excel. Desarrollado para uso interno en una red de unas cinco computadoras, con una interfaz simple en español.

Versión actual: **0.3 — en desarrollo y validación**.

## Funcionalidades

- Tablero de llaves con número de posición, dirección, disponibilidad y búsqueda mientras se escribe.
- Alta, edición y retiro de llaves, conservando el historial.
- Control de cantidades y de juegos independientes de una misma propiedad.
- Préstamos con identificación de la persona y registro de quién entregó la llave.
- Devoluciones con identificación del funcionario que recibió la llave.
- Cambio de ubicación e intercambio de números en el tablero físico.
- Historial de préstamos, devoluciones y cambios administrativos.
- Acceso con nombre y contraseña, perfiles de administrador y funcionario y opción de mantener la sesión abierta.
- Validación de documentos y teléfonos de distintos países.
- Exportación del historial en CSV y copias de seguridad.

## Tecnologías

Python, Flask, Waitress y SQLite en el servidor. HTML, CSS y JavaScript en la interfaz, con recursos locales y sin depender de bibliotecas visuales externas.

La aplicación y la base de datos se guardan en la computadora central. Las demás computadoras acceden desde el navegador; el archivo de la base de datos no se comparte directamente en la red.

## Cómo probar en Windows

1. Instalá Python 3.11 o posterior, de 64 bits, con la opción de agregarlo al PATH.
2. Descargá el proyecto y extraé los archivos.
3. Ejecutá `PREPARAR.bat` para instalar las dependencias. Este paso necesita Internet.
4. Ejecutá `INICIAR_PRUEBA.bat` y abrí `http://127.0.0.1:8080`.
5. Creá el primer acceso en la propia computadora. El modo de demostración usa propiedades ficticias.

Después de la preparación, los recursos de la aplicación funcionan localmente. El servidor debe permanecer iniciado mientras se usa el sistema.

Para instalación, actualización, uso en red, recuperación de acceso y restauración de respaldos, consultá la [guía de uso](docs/GUIA_USO_ES.md).

## Pruebas

Con las dependencias instaladas:

```sh
python -m unittest discover -s tests -v
node tests/test_validation_js.cjs
```

La versión 0.3 pasó 35 pruebas de Python y 23 casos de los validadores JavaScript en el entorno de desarrollo Linux. Consultá [VALIDACION.md](VALIDACION.md) para conocer los casos verificados y las comprobaciones pendientes.

## Estado del proyecto

Esta versión permite demostrar y validar el circuito de trabajo. Quedan pendientes la migración definitiva de la planilla, la evaluación con los funcionarios y las pruebas de rendimiento en las computadoras de la inmobiliaria. La instalación también contempla HTTPS interno, inicio automático y almacenamiento externo de los respaldos.

El repositorio contiene el código, el logo proporcionado y la documentación. Las planillas de clientes, bases de datos, contraseñas y archivos generados durante el uso no forman parte de la publicación.

## Autor

[Bruno Rafael Rodrigues Torres](https://github.com/brunotorres01)
