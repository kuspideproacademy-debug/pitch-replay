# Pitch Replay en Windows

Esta carpeta añade un primer flujo de instalación, prueba y empaquetado para Windows 10/11 de 64 bits. Utiliza el visor y los comandos que ya existen en el proyecto; todavía no es una interfaz de escritorio independiente con biblioteca de partidos.

## Requisitos

- Windows 10/11 de 64 bits.
- Python 3.12 (el script crea el entorno con `uv`).
- [uv para Windows](https://docs.astral.sh/uv/getting-started/installation/).
- Conexión a Internet durante la instalación de dependencias.

## Instalar y probar desde el código

Abre PowerShell en la raíz del repositorio y ejecuta:

```powershell
uv venv --python 3.12
uv pip install --python .venv\Scripts\python.exe -e .
.\.venv\Scripts\pitch-replay.exe demo --offline
```

Para abrir un clip de tracking ya convertido:

```powershell
.\.venv\Scripts\pitch-replay.exe view .\build\demo
```

El comando `demo --offline` genera datos sintéticos; no necesita un vídeo de partido ni descarga datos.

## Crear el ejecutable

Desde PowerShell, en la raíz del repositorio:

```powershell
.\windows\build_windows.ps1
```

El resultado esperado es `dist\PitchReplay\PitchReplay.exe`. Se genera en modo `onedir` para reducir problemas con bibliotecas nativas. La primera compilación descarga dependencias y puede tardar.

Prueba el paquete con:

```powershell
.\dist\PitchReplay\PitchReplay.exe demo --offline
```

Para distribuir la carpeta `dist\PitchReplay`, conserva todos sus archivos, no solo el `.exe`. Antes de publicar una versión, hay que probarla en un Windows limpio y revisar los avisos/licencias de las bibliotecas y del ejecutable FFmpeg incluido por `imageio-ffmpeg`.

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

## Límites de esta primera entrega

- El ejecutable empaqueta el visor de tracking existente, no una aplicación completa para analizar cualquier vídeo directamente.
- Para extraer tracking de un vídeo se necesita instalar el extra opcional `extract` y configurar calibración/modelos; no se incluye en este paquete base.
- Las estadísticas describen los tracks visibles y medibles en el clip, no identifican automáticamente a jugadores por nombre ni reconstruyen lo que queda fuera de cámara.
- La generación de este paquete debe validarse en Windows; no se considera probado hasta ejecutar el build y abrir el resultado en un equipo Windows real.
