# json-video-render

Autor: **Victor Jose Vazquez Preciado**. La IA es herramienta técnica; la autoría intelectual del sistema, los manifiestos y las piezas es suya.

Renderiza videos verticales **1080×1920 a 30 fps** desde un manifiesto JSON,
en local o en GitHub Actions.

## Vector gancho

El gancho NO son los ojos. El gancho es la **pregunta incompleta puesta sobre
la imagen**. La imagen pone la emoción, la pregunta deja el hueco y el hueco
obliga a quedarse.

- Cada pieza abre con imagen emocional en primer plano + pregunta corta e
  incompleta en letrero sobre la imagen.
- Ejemplos verificados: «¿Sabías que sufres…» (5,639 vistas) y
  «¿Por qué reaccionas…» (6,888 vistas). Mayor contraste e intensidad rindió más.
- La pregunta se responde dentro del video, nunca se cierra en la portada.
- Un solo tema central por pieza; si se repite en la secuencia, intercalar otro nodo.
- Sin micro-patrones, clusters, agujeritos ni texturas densas.
- Cierre exacto: «Aquí recorremos dos veces: hacia afuera y hacia adentro.
  Sígueme para tu pausa diaria».

## Uso

1. Pon tus imágenes en `assets/` (o clips con `"video"` en vez de `"imagen"`).
2. Edita o crea un manifiesto en `config/` (ver `config/ejemplo.json`).
3. Render local: `python3 engine/render.py config/ejemplo.json`
4. O en GitHub: pestaña **Actions → Render video desde JSON → Run workflow**,
   elige el manifiesto y descarga el MP4 del artefacto.

## Voz desde el JSON

El render genera la voz y el video según el manifiesto:

- Cada escena lleva `"texto"`: la locución de esa escena.
- `"voz": {"motor": "edge-tts", "voz": "es-MX-JorgeNeural", "velocidad": "+0%"}`
  elige la voz (otras: `es-MX-DaliaNeural`, `es-ES-AlvaroNeural`).
- Una sola voz por escena, jamás encimada: cada locución arranca en su
  escena y se acelera con `atempo` si no cabe.
- `"audio"` opcional es pista de fondo ya mezclada (`"audio_volumen"` 0–1).
- Sin `"texto"` ni `"audio"`, la salida es muda.
- La app `index.html` edita escenas, gancho, texto y voz, y exporta el JSON.
- Requiere `edge-tts` (`pip install edge-tts`); respaldo `espeak-ng`.

## Reglas duras

- Duración exacta = suma de escenas, verificada con ffprobe al final.
- Una sola voz por escena. Jamás voces encimadas.
- Sin subtítulos quemados por defecto; el letrero del gancho es parte de la escena.
- Requiere `ffmpeg` y `ffprobe` en el PATH.

## Verificación de especificaciones

`python3 tests/verificar.py` genera activos sintéticos y comprueba que el
MP4 cumple el JSON de entrada: duración exacta, 1080×1920, fps, una sola
pista de audio o salida muda, y voz dentro de la ventana de cada escena.
En GitHub corre solo en cada push (workflow **Verificar especificaciones**).

## Requerimientos validados

El motor valida cada manifiesto contra los requerimientos de la serie y
avisa sin bloquear el render tal cual: vector gancho (pregunta incompleta
en la primera escena), cierre exacto en la última locución, ritmo de
locución (aviso sobre 165 palabras/min) y sin subtítulos quemados.
