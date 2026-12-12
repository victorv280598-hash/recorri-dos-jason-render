#!/usr/bin/env python3
"""Renderiza video vertical 1080x1920 + voz desde un manifiesto JSON.

Uso: python3 engine/render.py config/ejemplo.json

Manifiesto:
{
  "id": "mi-video",
  "salida": "output/mi-video.mp4",
  "ancho": 1080, "alto": 1920, "fps": 30,
  "voz": {"motor": "edge-tts", "voz": "es-MX-JorgeNeural", "velocidad": "+0%"},
  "audio": null,               // pista de fondo opcional, ya mezclada
  "escenas": [
    {"imagen": "assets/escena-01.jpg", "duracion": 4.0,
     "gancho": "¿Por qué reaccionas…", "zoom": 1.08,
     "texto": "¿Por qué reaccionas antes de pensar?"}
  ]
}

La voz se genera por escena desde "texto" (edge-tts; respaldo espeak-ng),
una sola voz por escena, jamás encimada: cada locución arranca en el
inicio de su escena y, si dura más que la escena, se acelera con atempo
hasta caber. Sin "texto" ni "audio", la salida es muda. Duración exacta
= suma de escenas, verificación final con ffprobe.
"""
import json
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def run(cmd):
    print("+", " ".join(str(c) for c in cmd))
    subprocess.run([str(c) for c in cmd], check=True)


def probe(path):
    out = subprocess.check_output([
        "ffprobe", "-v", "quiet", "-print_format", "json",
        "-show_format", "-show_streams", str(path)])
    return json.loads(out)


def generar_voz(texto, destino, cfg):
    """Genera la locución de una escena. Devuelve la ruta del audio."""
    voz = cfg.get("voz", "es-MX-JorgeNeural")
    velocidad = cfg.get("velocidad", "+0%")
    edge = shutil.which("edge-tts")
    if edge:
        try:
            run([edge, "--voice", voz, f"--rate={velocidad}",
                 "--text", texto, "--write-media", str(destino)])
            return destino
        except subprocess.CalledProcessError:
            print("edge-tts falló, pruebo espeak-ng")
    espeak = shutil.which("espeak-ng") or shutil.which("espeak")
    if espeak:
        wav = destino.with_suffix(".wav")
        run([espeak, "-v", "es", "-s", "150", "-w", str(wav), texto])
        return wav
    # Último respaldo: flite dentro de ffmpeg (voz robótica, solo emergencia)
    wav = destino.with_suffix(".wav")
    limpio = texto.replace("'", " ").replace(":", " ").replace("\\", " ")
    run(["ffmpeg", "-y", "-f", "lavfi",
         "-i", f"flite=text='{limpio}':voice=slt", str(wav)])
    return wav


CIERRE = ("Aquí recorremos dos veces: hacia afuera y hacia adentro. "
          "Sígueme para tu pausa diaria")


def avisos_requerimientos(m):
    """Valida el manifiesto contra los requerimientos de Victor.

    No bloquea el render (tal cual manda el manifiesto): avisa.
    """
    avisos = []
    escenas = m.get("escenas") or []
    if escenas and not escenas[0].get("gancho"):
        avisos.append("Vector gancho: la primera escena no trae pregunta "
                      "incompleta sobre la imagen")
    for i, e in enumerate(escenas):
        g = e.get("gancho") or ""
        if i == 0 and g and not g.rstrip().rstrip("»").endswith(("…", "...")):
            avisos.append(f"Escena {i+1}: el gancho no está incompleto "
                          "(debe dejar el hueco, p. ej. terminar en …)")
        texto = e.get("texto") or ""
        if texto:
            ppm = len(texto.split()) / float(e["duracion"]) * 60
            if ppm > 165:
                avisos.append(f"Escena {i+1}: ritmo {ppm:.0f} palabras/min, "
                              "apretado (la voz se acelerará para caber)")
    ultimo = (escenas[-1].get("texto") or "") if escenas else ""
    if ultimo and CIERRE not in ultimo:
        avisos.append("Cierre exacto: la última locución no trae «" +
                      CIERRE + "»")
    # subtitulos_globales.mostrar=true en el manifiesto manda: se queman
    # por bloques de palabras; sin esa orden, no se quema ninguno.
    return avisos


def generar_imagen(e, destino, w, h):
    """El JSON trae la descripción visual: el repositorio genera la imagen.

    Arte editorial procedural en pergamino con la paleta de la escena,
    formas amplias y gradientes suaves, sin micro-patrones.
    """
    from PIL import Image, ImageDraw
    desc = (e.get("descripcion_visual") or "").lower()
    crema, azul, ambar, lima = (244,239,230), (35,34,104), (160,115,81), (210,250,27)
    img = Image.new("RGB", (w, h), crema)
    d = ImageDraw.Draw(img, "RGBA")
    for y in range(h):  # gradiente amplio crema -> ámbar suave
        t = y / h
        d.line([(0, y), (w, y)], fill=(int(crema[0]+(ambar[0]-crema[0])*t*0.35),
               int(crema[1]+(ambar[1]-crema[1])*t*0.35),
               int(crema[2]+(ambar[2]-crema[2])*t*0.35)))
    cx, cy = w//2, h//2
    if any(k in desc for k in ("rostro", "ojos", "cara")):
        d.ellipse([cx-380, cy-560, cx+380, cy+560], fill=azul+(235,))
        for dx in (-170, 170):
            d.ellipse([cx+dx-110, cy-190, cx+dx+110, cy+30], fill=crema)
            d.ellipse([cx+dx-45, cy-125, cx+dx+45, cy-35], fill=(20,16,31))
        d.arc([cx-180, cy+120, cx+180, cy+420], 20, 160, fill=crema, width=18)
    elif any(k in desc for k in ("cerebro", "supraquiasm", "hipotálamo", "núcleo")):
        d.ellipse([cx-420, cy-380, cx+420, cy+380], outline=azul, width=26)
        d.ellipse([cx-90, cy-40, cx+90, cy+140], fill=lima)
        d.ellipse([cx-320, cy-260, cx+320, cy+260], outline=ambar, width=10)
    elif any(k in desc for k in ("vela", "faro", "medianoche")):
        d.polygon([(cx, cy-520), (cx+520, cy+200), (cx-520, cy+200)], fill=ambar+(110,))
        d.rectangle([cx-70, cy-80, cx+70, cy+520], fill=azul)
        d.ellipse([cx-55, cy-260, cx+55, cy-60], fill=(232,174,13))
    elif any(k in desc for k in ("reloj de arena", "engranaje", "hígado")):
        d.polygon([(cx-320, cy-520), (cx+320, cy-520), (cx, cy)], outline=ambar, width=22)
        d.polygon([(cx-320, cy+520), (cx+320, cy+520), (cx, cy)], outline=ambar, width=22)
        d.ellipse([cx-120, cy+240, cx+120, cy+480], fill=ambar+(200,))
    elif any(k in desc for k in ("amanecer", "exhala", "solar")):
        d.ellipse([cx-340, cy-340, cx+340, cy+340], fill=lima+(220,))
        d.ellipse([cx-200, cy-200, cx+200, cy+200], fill=(232,174,13,235))
        d.rectangle([0, cy+340, w, h], fill=azul+(235,))
    elif any(k in desc for k in ("emblema", "circular")):
        for r, col in ((420, azul), (330, ambar), (240, lima)):
            d.ellipse([cx-r, cy-r, cx+r, cy+r], outline=col, width=20)
        d.ellipse([cx-70, cy-70, cx+70, cy+70], fill=lima)
    else:
        d.ellipse([cx-420, cy-420, cx+420, cy+420], fill=azul+(200,))
        d.ellipse([cx-260, cy-260, cx+260, cy+260], fill=ambar+(200,))
        d.ellipse([cx-110, cy-110, cx+110, cy+110], fill=lima)
    destino.parent.mkdir(parents=True, exist_ok=True)
    img.save(destino, quality=92)
    return destino


def main():
    if len(sys.argv) < 2:
        sys.exit("Uso: python3 engine/render.py <manifiesto.json>")
    manifest_path = (ROOT / sys.argv[1]).resolve()
    m = json.loads(manifest_path.read_text(encoding="utf-8"))
    # Adaptador: acepta el manifiesto de producción de Victor tal cual
    # (indice_proyecto / configuracion_tecnica / escenas con duracion_s,
    # narracion y texto_en_pantalla) además del formato simple.
    cfg = m.get("configuracion_tecnica") or {}
    if cfg.get("resolucion") and "ancho" not in m:
        m["ancho"], m["alto"] = (int(x) for x in cfg["resolucion"].split("x"))
    m.setdefault("fps", cfg.get("fps", 30))
    idx = m.get("indice_proyecto") or {}
    m.setdefault("id", idx.get("id_trazable", "video"))
    m.setdefault("salida", f"salida/{m['id']}.mp4")
    camaras = {  # movimiento_camara -> zoom final
        "dolly_in_veloz": 1.18, "slow_zoom_continuo": 1.10,
        "paneo_horizontal_suave": 1.06, "traveling_circular": 1.12,
        "retroceso_lento": 1.02, "fijo_centrado": 1.01}
    for e in m.get("escenas") or []:
        e.setdefault("duracion", e.get("duracion_s"))
        e.setdefault("texto", e.get("narracion", ""))
        e.setdefault("gancho", e.get("texto_en_pantalla", ""))
        e.setdefault("zoom", camaras.get(e.get("movimiento_camara"), 1.05))
    sub = m.get("subtitulos_globales") or {}
    if sub.get("mostrar"):
        m["subtitulos"] = True
        m["subtitulos_palabras"] = int(sub.get("palabras_por_bloque", 3))
    w, h, fps = m.get("ancho", 1080), m.get("alto", 1920), m.get("fps", 30)
    escenas = m.get("escenas") or []
    if not escenas:
        sys.exit("Manifiesto sin escenas")
    for i, e in enumerate(escenas):
        if float(e.get("duracion", 0)) <= 0:
            sys.exit(f"Escena {i+1}: duración debe ser mayor que 0")
        ruta = e.get("video") or e.get("imagen")
        if ruta and not (ROOT / ruta).exists():
            ruta = None  # se genera desde descripcion_visual
        if not ruta:
            destino = ROOT / "assets" / f"generada-{i+1:02d}.jpg"
            generar_imagen(e, destino, w, h)
            e["imagen"] = str(destino.relative_to(ROOT))
    total = sum(float(e["duracion"]) for e in escenas)
    salida = ROOT / m.get("salida", f"output/{m.get('id', 'video')}.mp4")
    salida.parent.mkdir(parents=True, exist_ok=True)
    cfg_voz = m.get("voz") or {}
    for aviso in avisos_requerimientos(m):
        print("AVISO requerimientos:", aviso)

    # 1) Voz por escena
    tmp = Path(tempfile.mkdtemp(prefix="voz-"))
    voces = []  # (ruta, inicio, duracion_escena)
    inicio = 0.0
    for i, e in enumerate(escenas):
        dur = float(e["duracion"])
        if e.get("audio_voz"):
            voces.append((ROOT / e["audio_voz"], inicio, dur))
        elif e.get("texto"):
            ruta = generar_voz(e["texto"], tmp / f"voz-{i:02d}.mp3", cfg_voz)
            voces.append((ruta, inicio, dur))
        inicio += dur

    # 2) Video: las escenas largas se subdividen en más escenas visuales
    # cortas (máx. ~4 s), misma imagen con zoom/paneo alternado; la voz
    # sigue en la ventana de su escena original, sin encimarse.
    visuales = []
    for e in escenas:
        dur = float(e["duracion"])
        partes = max(1, round(dur / 4.0)) if m.get("subdividir", True) else 1
        for k in range(partes):
            v = dict(e)
            v["duracion"] = dur / partes
            v["zoom"] = float(e.get("zoom", 1.05)) + (0.03 if k % 2 else 0.0)
            v["paneo"] = k % 3  # 0 centro, 1 izquierda, 2 derecha
            if k > 0:
                v["gancho"] = ""
            visuales.append(v)
    inputs, filters, labels = [], [], []
    for i, e in enumerate(visuales):
        dur = float(e["duracion"])
        frames = round(dur * fps)
        zoom = float(e.get("zoom", 1.08))
        if e.get("video"):
            inputs += ["-stream_loop", "-1", "-t", str(dur), "-i", str(ROOT / e["video"])]
            base = (f"[{i}:v]scale={w}:{h}:force_original_aspect_ratio=increase,"
                    f"crop={w}:{h},fps={fps},trim=duration={dur},setpts=PTS-STARTPTS")
        else:
            inputs += ["-loop", "1", "-t", str(dur), "-i", str(ROOT / e["imagen"])]
            paneo = e.get("paneo", 0)
            xoff = {0: "(iw-ow)/2", 1: "0", 2: "iw-ow"}[paneo]
            base = (f"[{i}:v]scale={w*2}:{h*2}:force_original_aspect_ratio=increase,"
                    f"crop={w*2}:{h*2}:x='{xoff}':y='(ih-oh)/2',"
                    f"zoompan=z='min(1+({zoom}-1)*on/{frames},{zoom})'"
                    f":d={frames}:s={w}x{h}:fps={fps}")
        if m.get("subtitulos") and e.get("texto"):
            palabras = e["texto"].split()
            bloque = int(m.get("subtitulos_palabras", 3))
            bloques = [" ".join(palabras[k:k+bloque])
                       for k in range(0, len(palabras), bloque)]
            paso = dur / max(1, len(bloques))
            for j, txt_b in enumerate(bloques):
                t = txt_b.replace("'", "\\'").replace(":", "\\:")
                base += (f",drawtext=text='{t}':fontsize=54"
                         f":fontcolor=0x1A1A1A:box=1:boxcolor=0xF4EFE6@0.92"
                         f":boxborderw=18:x=(w-text_w)/2:y=h*0.84"
                         f":enable='between(t,{j*paso:.2f},{(j+1)*paso:.2f})'")
        if e.get("gancho"):
            txt = e["gancho"].replace("'", "\\'").replace(":", "\\:")
            base += (f",drawtext=text='{txt}':fontsize=64:fontcolor=0x1A1A1A"
                     f":box=1:boxcolor=0xF4EFE6@0.92:boxborderw=24"
                     f":x=(w-text_w)/2:y=h*0.72")
        filters.append(base + f"[v{i}]")
        labels.append(f"[v{i}]")
    filters.append("".join(labels) + f"concat=n={len(visuales)}:v=1:a=0[vout]")

    # 3) Audio: voces en su ventana + fondo opcional
    cmd = ["ffmpeg", "-y", *inputs]
    idx = len(visuales)
    audio_labels = []
    for ruta, ini, dur in voces:
        cmd += ["-i", str(ruta)]
        dur_voz = float(probe(ruta)["format"]["duration"])
        cadena = f"[{idx}:a]aresample=48000"
        if dur_voz > dur:  # acelera para caber en su escena, sin encimar
            factor = dur_voz / dur
            while factor > 2.0:  # atempo acepta máximo 2.0 por filtro
                cadena += ",atempo=2.0"
                factor /= 2.0
            cadena += f",atempo={factor:.4f}"
        cadena += (f",atrim=0:{dur},asetpts=PTS-STARTPTS,"
                   f"adelay={round(ini * 1000)}:all=1,"
                   f"apad=whole_dur={total}[a{idx}]")
        filters.append(cadena)
        audio_labels.append(f"[a{idx}]")
        idx += 1
    if m.get("audio"):
        cmd += ["-i", str(ROOT / m["audio"])]
        vol = float(m.get("audio_volumen", 0.25 if voces else 1.0))
        filters.append(f"[{idx}:a]aresample=48000,volume={vol},"
                       f"atrim=0:{total},apad=whole_dur={total}[a{idx}]")
        audio_labels.append(f"[a{idx}]")
        idx += 1
    if len(audio_labels) > 1:
        filters.append("".join(audio_labels) +
                       f"amix=inputs={len(audio_labels)}:normalize=0[aout]")
    elif audio_labels:
        filters.append(f"{audio_labels[0]}anull[aout]")

    cmd += ["-filter_complex", ";".join(filters), "-map", "[vout]"]
    if audio_labels:
        cmd += ["-map", "[aout]", "-c:a", "aac", "-b:a", "192k"]
    cmd += ["-r", str(fps), "-c:v", "libx264", "-pix_fmt", "yuv420p",
            "-t", str(total), str(salida)]
    run(cmd)

    info = probe(salida)
    dur_real = float(info["format"]["duration"])
    streams = info["streams"]
    video = next(s for s in streams if s["codec_type"] == "video")
    audios = [s for s in streams if s["codec_type"] == "audio"]
    assert (video["width"], video["height"]) == (w, h), "resolución incorrecta"
    assert abs(dur_real - total) < 0.15, f"duración {dur_real} != {total}"
    if not audio_labels:
        assert not audios, "salida muda pedida pero trae audio"
    print(f"OK {salida} · {dur_real:.3f}s · {w}x{h} · {fps}fps · "
          f"{len(visuales)} escenas visuales · {len(voces)} locuciones · "
          f"{'con audio' if audios else 'sin audio'}")


if __name__ == "__main__":
    main()
