# Pitch Replay en Windows

Primera versión de la interfaz de escritorio en español para Windows 10/11 de 64 bits. La aplicación permite trabajar con carpetas de tracking compatibles con el formato del proyecto y ofrece un flujo opcional de calibración y extracción desde vídeo.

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
- **Importar datos abiertos:** descarga un intervalo de un partido público de Metrica o SkillCorner a partir de su ID; requiere conexión a Internet.
- **Calibrar vídeo:** abre el asistente para marcar referencias del terreno de juego y guardar la calibración.
- **Extraer tracking:** procesa el vídeo calibrado y carga el resultado para analizarlo.
- **Reproducir partido:** abre el visor táctico con sus controles de teclado.
- **Identificar jugadores:** permite asociar manualmente un ID de trayectoria con un nombre y dorsal; la asignación se guarda en `players.json` dentro de la carpeta del análisis y se recupera al volver a abrirlo. También permite exportar una plantilla CSV para completar nombres y dorsales en una hoja de cálculo e importarla de nuevo. Permite además asignar al track seleccionado un jugador de una plantilla de equipo reutilizable.
- **Ver estadísticas:** presenta un resumen colectivo y una tabla filtrable por equipo con distancia, velocidades, sprints y porcentaje de muestras observadas; permite seleccionar cada track para ver sus métricas.
- **Exportar vídeo MP4:** genera un vídeo del campo y del tracking. Incluye las anotaciones tácticas guardadas para cada intervalo de fotogramas.

## Anotación táctica sobre el vídeo original

La opción **Anotar vídeo original** abre el vídeo en un editor fotograma a fotograma y requiere las dependencias opcionales de vídeo (extra `extract`, que incluye OpenCV). Permite avanzar y retroceder un fotograma, dibujar flechas, líneas, zonas y textos directamente sobre la imagen y asignar a cada anotación un intervalo temporal. Las posiciones se guardan normalizadas respecto al tamaño del vídeo en `video_annotations.json`, junto a la carpeta del análisis. Para conservar estas anotaciones al exportar, elige incluir el vídeo original anotado: el MP4 resultante muestra el vídeo anotado y la representación táctica en paralelo. La exportación lateral requiere el extra opcional de extracción y que la frecuencia de imagen del vídeo coincida con la del tracking. El MP4 generado actualmente no conserva la pista de audio original.

## Secuencias animadas de jugadores y balón

La opción **Secuencias de movimiento** permite crear elementos manuales (jugadores o balón) y colocar puntos clave sobre el campo en distintos fotogramas. Pitch Replay interpola linealmente las posiciones entre esos puntos y dibuja el recorrido y la posición animada en el visor y en el MP4 exportado. Cada secuencia puede tener nombre y color propios; se guarda en `movement_sequences.json` dentro de la carpeta del análisis. La animación es una anotación táctica manual, no un seguimiento automático ni una predicción de movimiento.

## Editor táctico

Abre **Editor táctico** con un análisis guardado para dibujar sobre el terreno de juego. Incluye flechas de movimiento, líneas, zonas rectangulares y etiquetas de texto. Cada anotación tiene un intervalo temporal en segundos (desde/hasta), por lo que aparece únicamente durante ese tramo del replay. Las coordenadas se guardan en metros relativos al terreno de juego, en `annotations.json` dentro de la carpeta del análisis. Las anotaciones se muestran en el visor y se incorporan al MP4 exportado. Este editor dibuja sobre la representación táctica del campo; no modifica ni dibuja directamente sobre los píxeles del vídeo original.

## Plantillas reutilizables de equipos

La opción **Plantillas de equipos** permite crear equipos y mantener sus jugadores con nombre y dorsal. Estas plantillas se guardan fuera de la carpeta de cada partido, en `%APPDATA%\\PitchReplay\\rosters.json` en Windows, por lo que pueden reutilizarse en distintos análisis del mismo usuario de Windows. Desde **Identificar jugadores**, selecciona una trayectoria y pulsa **Asignar desde plantilla** para elegir el equipo y el jugador correspondiente. La asignación al track sigue siendo manual: Pitch Replay no reconoce automáticamente dorsales ni garantiza la identidad visual entre partidos. La plantilla global y las asignaciones específicas del análisis son datos separados.

## Plantilla de jugadores CSV

Desde **Identificar jugadores**, utiliza **Exportar CSV** para crear una plantilla con los IDs de trayectoria y el equipo/rol. Completa las columnas `nombre` y `dorsal` en Excel o una hoja de cálculo y utiliza **Importar CSV**. Conserva la columna `track_id` sin modificar: cada ID debe pertenecer al análisis abierto. La importación valida IDs desconocidos y duplicados antes de guardar. Las filas incluidas actualizan sus asignaciones; las filas omitidas mantienen lo que ya tenían, y una fila con nombre y dorsal vacíos elimina la asignación de ese track. El archivo se guarda en `players.json`, igual que las ediciones manuales.

## Importación de datos abiertos

Selecciona Metrica o SkillCorner, introduce un ID de partido admitido por el catálogo público de Kloppy y define los segundos inicial y final. La importación requiere conexión a Internet y depende de que el proveedor mantenga disponible ese partido. El resultado se guarda como una carpeta de análisis compatible con el visor.

## Extracción desde vídeo

La calibración y la extracción necesitan las dependencias opcionales y los modelos del detector. Para instalar el extra desde el código:

~~~powershell
uv pip install --python .venv\Scripts\python.exe -e ".[extract]"
~~~

La extracción utiliza el detector RF-DETR configurado por el proyecto y puede descargar pesos de modelo durante el primer uso. Se recomienda probar primero con un vídeo corto, continuo y con una vista amplia del terreno. Revisa y corrige la calibración antes de interpretar las posiciones.

## Crear un acceso directo en el escritorio

Después de instalar Pitch Replay o generar el ejecutable, abre la carpeta `windows` y haz doble clic en `crear_acceso_directo.bat`. El asistente crea **Pitch Replay.lnk** en el escritorio de Windows. Si ya existe `dist\PitchReplay\PitchReplay.exe`, el acceso directo abre esa versión; si no, utiliza el Python del entorno virtual `.venv`. Si todavía no has instalado ni compilado la aplicación, ejecuta primero `build_windows.ps1`.

También puedes crear el acceso directo desde PowerShell:

~~~powershell
.\windows\create_desktop_shortcut.ps1
~~~

## Crear el ejecutable de Windows

Desde PowerShell, en la raíz del repositorio:

~~~powershell
.\windows\build_windows.ps1
~~~

El resultado esperado es dist\PitchReplay\PitchReplay.exe. La compilación normal incluye la interfaz, el visor, estadísticas y exportación para clips de tracking ya preparados.

Para incluir también las dependencias de extracción de vídeo (paquete considerablemente mayor):

~~~powershell
.\windows\build_windows.ps1 -IncludeExtraction
~~~

Se empaqueta en modo carpeta (onedir) para incluir las bibliotecas nativas. Distribuye la carpeta completa, no únicamente el ejecutable. La compilación debe ejecutarse en Windows. Antes de distribuirla, abre el programa en un equipo Windows limpio y verifica reproducción y exportación. El paquete utiliza FFmpeg a través de imageio-ffmpeg; revisa las condiciones de redistribución descritas en docs/dependencies.md.

## Interpretación de las estadísticas individuales

La tabla identifica cada trayectoria mediante el ID del track. No asigna nombres ni dorsales automáticamente. La herramienta **Identificar jugadores** permite introducir manualmente nombre y dorsal para cada ID; esta información complementaria se guarda en `players.json` y no modifica `match.json` ni `frames.parquet`. La asociación es específica de ese clip y no garantiza que el mismo ID represente al mismo futbolista en otro partido. Las velocidades y distancias se calculan a partir de muestras observadas y tramos válidos; los resultados pueden quedar incompletos si hay oclusiones, cambios de cámara o tracking parcial. No deben interpretarse como mediciones GPS. Cuando se asignan manualmente, los nombres y dorsales también se muestran en las etiquetas del visor y en las exportaciones MP4 normales; el modo de velocidad conserva las etiquetas de velocidad.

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

- La extracción desde vídeo depende de la calibración de campo, del detector y de las dependencias opcionales. No es una identificación nominal de cada futbolista.
- No hay reconocimiento fiable de eventos ni reconstrucción de acciones fuera de cámara.
- Las métricas se calculan sobre tracks visibles y muestras válidas, no equivalen a datos GPS ni representan necesariamente el partido completo.
- El ejecutable aún necesita validación práctica en Windows; no se considera una versión de distribución hasta superar esas pruebas.
