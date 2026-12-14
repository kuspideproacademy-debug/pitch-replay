# Pitch Replay en Windows

Primera versión de la interfaz de escritorio en español para Windows 10/11 de 64 bits. La aplicación permite trabajar con carpetas de tracking compatibles con el formato del proyecto.

## Requisitos para ejecutar desde el código

- Windows 10/11 de 64 bits.
- Python 3.12.
- [uv para Windows](https://docs.astral.sh/uv/getting-started/installation/).
- Conexión a Internet durante la instalación.

## Instalar y abrir la interfaz

Desde PowerShell, en la raíz del repositorio:

~~~powershell
uv venv --python 3.12
uv pip install --python .venv\Scripts\python.exe -e .
uv run --python .venv\Scripts\python.exe -m pitch_replay.gui
~~~

La ventana incluye:

- **Crear demostración:** genera un clip sintético sin descargar datos.
- **Abrir análisis:** carga una carpeta que contenga match.json y los datos de tracking.
- **Reproducir partido:** abre el visor táctico con sus controles de teclado.
- **Ver estadísticas:** muestra las métricas calculadas para los tracks disponibles.
- **Exportar vídeo MP4:** genera un vídeo del campo y del tracking.

## Crear el ejecutable de Windows

Desde PowerShell, en la raíz del repositorio:

~~~powershell
.\windows\build_windows.ps1
~~~

El resultado esperado es dist\PitchReplay\PitchReplay.exe. Se empaqueta en modo carpeta (onedir) para incluir las bibliotecas nativas. Distribuye la carpeta completa, no únicamente el ejecutable.

La compilación debe ejecutarse en Windows. Antes de distribuirla, abre el programa en un equipo Windows limpio y verifica reproducción y exportación. El paquete utiliza FFmpeg a través de imageio-ffmpeg; revisa las condiciones de redistribución descritas en docs/dependencies.md.

## Controles del visor

| Tecla | Acción |
| --- | --- |
| Espacio | Pausar / reanudar |
| Flechas izquierda/derecha | Retroceder / avanzar 5 segundos |
| Flechas arriba/abajo | Cambiar velocidad |
| 1 / 2 / 3 / 4 | Velocidad 0,5× / 1× / 2× / 4× |
| R | Volver al inicio |
| L | Cambiar etiquetas |
| C / D / T | Control de espacio / líneas / trayectorias |
| H / S / I | Mapa de calor / forma del equipo / HUD |
| Clic izquierdo | Seleccionar jugador |
| Esc | Cerrar visor |

## Límites actuales

- Esta interfaz trabaja con tracking ya importado o generado. Todavía no convierte automáticamente cualquier vídeo de partido en datos de jugadores.
- La extracción desde vídeo requiere el extra opcional extract, calibración de campo y modelos de detección; no forma parte del instalador base.
- No hay identificación automática de futbolistas por nombre, reconocimiento fiable de eventos ni reconstrucción de acciones fuera de cámara.
- Las métricas se calculan sobre tracks visibles y muestras válidas, no equivalen a datos GPS ni representan necesariamente el partido completo.
- El ejecutable aún necesita validación práctica en Windows; no se considera una versión de distribución hasta superar esas pruebas.
