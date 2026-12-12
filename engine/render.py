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
        if g and not g.rstrip().endswith(("…", "...")):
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
    if m.get("subtitulos"):
        avisos.append("Sin subtítulos quemados: el manifiesto los pide y "
                      "el motor no los quema; el letrero del gancho es "
                      "parte de la escena")
    return avisos


def main():
    if len(sys.argv) < 2:
        sys.exit("Uso: python3 engine/render.py <manifiesto.json>")
    manifest_path = (ROOT / sys.argv[1]).resolve()
    m = json.loads(manifest_path.read_text(encoding="utf-8"))
    w, h, fps = m.get("ancho", 1080), m.get("alto", 1920), m.get("fps", 30)
    escenas = m.get("escenas") or []
    if not escenas:
        sys.exit("Manifiesto sin escenas")
    for i, e in enumerate(escenas):
        if float(e.get("duracion", 0)) <= 0:
            sys.exit(f"Escena {i+1}: duración debe ser mayor que 0")
        ruta = e.get("video") or e.get("imagen")
        if not ruta:
            sys.exit(f"Escena {i+1}: falta imagen o video")
        if not (ROOT / ruta).exists():
            sys.exit(f"Escena {i+1}: no existe {ruta} en el repo")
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
        if e.get("texto"):
            ruta = generar_voz(e["texto"], tmp / f"voz-{i:02d}.mp3", cfg_voz)
            voces.append((ruta, inicio, dur))
        inicio += dur

    # 2) Video por escena
    inputs, filters, labels = [], [], []
    for i, e in enumerate(escenas):
        dur = float(e["duracion"])
        frames = round(dur * fps)
        zoom = float(e.get("zoom", 1.08))
        if e.get("video"):
            inputs += ["-stream_loop", "-1", "-t", str(dur), "-i", str(ROOT / e["video"])]
            base = (f"[{i}:v]scale={w}:{h}:force_original_aspect_ratio=increase,"
                    f"crop={w}:{h},fps={fps},trim=duration={dur},setpts=PTS-STARTPTS")
        else:
            inputs += ["-loop", "1", "-t", str(dur), "-i", str(ROOT / e["imagen"])]
            base = (f"[{i}:v]scale={w*2}:{h*2}:force_original_aspect_ratio=increase,"
                    f"crop={w*2}:{h*2},"
                    f"zoompan=z='min(1+({zoom}-1)*on/{frames},{zoom})'"
                    f":d={frames}:s={w}x{h}:fps={fps}")
        if e.get("gancho"):
            txt = e["gancho"].replace("'", "\\'").replace(":", "\\:")
            base += (f",drawtext=text='{txt}':fontsize=64:fontcolor=0x1A1A1A"
                     f":box=1:boxcolor=0xF4EFE6@0.92:boxborderw=24"
                     f":x=(w-text_w)/2:y=h*0.72")
        filters.append(base + f"[v{i}]")
        labels.append(f"[v{i}]")
    filters.append("".join(labels) + f"concat=n={len(escenas)}:v=1:a=0[vout]")

    # 3) Audio: voces en su ventana + fondo opcional
    cmd = ["ffmpeg", "-y", *inputs]
    idx = len(escenas)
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
          f"{len(voces)} locuciones · "
          f"{'con audio' if audios else 'sin audio'}")


if __name__ == "__main__":
    main()
