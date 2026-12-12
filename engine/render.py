#!/usr/bin/env python3
"""Renderiza un video vertical 1080x1920 desde un manifiesto JSON.

Uso: python3 engine/render.py config/ejemplo.json

Reglas duras: una sola pista de audio, sin voces encimadas (el audio viene
ya mezclado o no viene), duración exacta = suma de escenas, verificación
final con ffprobe. Sin "audio" en el manifiesto, la salida es muda.
"""
import json
import subprocess
import sys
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


def main():
    if len(sys.argv) < 2:
        sys.exit("Uso: python3 engine/render.py <manifiesto.json>")
    manifest_path = (ROOT / sys.argv[1]).resolve()
    m = json.loads(manifest_path.read_text(encoding="utf-8"))
    w, h, fps = m.get("ancho", 1080), m.get("alto", 1920), m.get("fps", 30)
    escenas = m["escenas"]
    total = sum(float(e["duracion"]) for e in escenas)
    salida = ROOT / m.get("salida", f"output/{m.get('id', 'video')}.mp4")
    salida.parent.mkdir(parents=True, exist_ok=True)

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
            base += (f",drawtext=text='{txt}':fontsize=64:fontcolor=black"
                     f":box=1:boxcolor=white@0.85:boxborderw=24"
                     f":x=(w-text_w)/2:y=h*0.72")
        filters.append(base + f"[v{i}]")
        labels.append(f"[v{i}]")

    filters.append("".join(labels) + f"concat=n={len(escenas)}:v=1:a=0[vout]")
    cmd = ["ffmpeg", "-y", *inputs]
    if m.get("audio"):
        cmd += ["-i", str(ROOT / m["audio"])]
    cmd += ["-filter_complex", ";".join(filters), "-map", "[vout]"]
    if m.get("audio"):
        cmd += ["-map", f"{len(escenas)}:a", "-c:a", "aac", "-b:a", "192k",
                "-shortest"]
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
    if not m.get("audio"):
        assert not audios, "salida muda pedida pero trae audio"
    print(f"OK {salida} · {dur_real:.3f}s · {w}x{h} · {fps}fps · "
          f"{'con audio' if audios else 'sin audio'}")


if __name__ == "__main__":
    main()
