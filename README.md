# json-video-render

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

## Reglas duras

- Duración exacta = suma de escenas, verificada con ffprobe al final.
- Una sola pista de audio, ya mezclada, o salida muda. Jamás voces encimadas.
- Sin subtítulos quemados por defecto; el letrero del gancho es parte de la escena.
- Requiere `ffmpeg` y `ffprobe` en el PATH.
