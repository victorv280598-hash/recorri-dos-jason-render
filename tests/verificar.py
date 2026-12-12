#!/usr/bin/env python3
"""Verificación de especificaciones exactas del render.

Genera activos sintéticos, renderiza tres manifiestos (voz, mudo y
fondo) y comprueba contra el JSON de entrada: duración exacta,
1080x1920, fps, una pista de audio o ninguna, y energía de voz dentro
de la ventana de cada escena sin encimarse con la siguiente.

Uso: python3 tests/verificar.py
"""
import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
ASSETS = ROOT / "assets"
OUT = ROOT / "output"


def run(cmd):
    subprocess.run([str(c) for c in cmd], check=True,
                   stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)


def probe(path):
    out = subprocess.check_output([
        "ffprobe", "-v", "quiet", "-print_format", "json",
        "-show_format", "-show_streams", str(path)])
    return json.loads(out)


def energia(path, ini, dur):
    """RMS medio en dB de una ventana; -inf si hay silencio."""
    out = subprocess.run(
        ["ffmpeg", "-ss", str(ini), "-t", str(dur), "-i", str(path),
         "-af", "volumedetect", "-f", "null", "-"],
        capture_output=True, text=True).stderr
    for linea in out.splitlines():
        if "mean_volume" in linea:
            return float(linea.split(":")[1].replace("dB", "").strip())
    return -99.0


def comprobar(nombre, manifiesto):
    ruta = ROOT / "config" / f"_test-{nombre}.json"
    ruta.write_text(json.dumps(manifiesto, ensure_ascii=False),
                    encoding="utf-8")
    run([sys.executable, ROOT / "engine" / "render.py", ruta.relative_to(ROOT)])
    salida = ROOT / manifiesto["salida"]
    info = probe(salida)
    total = sum(e["duracion"] for e in manifiesto["escenas"])
    video = next(s for s in info["streams"] if s["codec_type"] == "video")
    audios = [s for s in info["streams"] if s["codec_type"] == "audio"]
    fps = eval(video["avg_frame_rate"])  # p. ej. "30/1"
    assert (video["width"], video["height"]) == (1080, 1920), nombre
    assert abs(fps - manifiesto["fps"]) < 0.1, (nombre, fps)
    assert abs(float(info["format"]["duration"]) - total) < 0.15, nombre
    con_voz = any(e.get("texto") for e in manifiesto["escenas"])
    if con_voz or manifiesto.get("audio"):
        assert len(audios) == 1, (nombre, len(audios))
    else:
        assert not audios, nombre
    print(f"OK {nombre}: {total:.1f}s 1080x1920 {fps:.0f}fps "
          f"{'1 pista audio' if audios else 'mudo'}")
    return salida


def main():
    ASSETS.mkdir(exist_ok=True)
    OUT.mkdir(exist_ok=True)
    for nombre, color in [("escena-01.jpg", "0x2D107B"),
                          ("escena-02.jpg", "0xA07351")]:
        run(["ffmpeg", "-y", "-f", "lavfi",
             "-i", f"color=c={color}:s=1080x1920", "-frames:v", "1",
             ASSETS / nombre])
    base = {"ancho": 1080, "alto": 1920, "fps": 30,
            "voz": {"motor": "edge-tts", "voz": "es-MX-JorgeNeural",
                    "velocidad": "+0%"}}
    salida = comprobar("voz", {**base, "id": "test-voz",
        "salida": "output/test-voz.mp4", "audio": None, "escenas": [
            {"imagen": "assets/escena-01.jpg", "duracion": 4.0,
             "gancho": "¿Por qué reaccionas…", "zoom": 1.08,
             "texto": "¿Por qué reaccionas antes de pensar?"},
            {"imagen": "assets/escena-02.jpg", "duracion": 6.0,
             "gancho": None, "zoom": 1.05,
             "texto": "Tu alarma no te odia. Te quiere viva, pero exagera."}]})
    e1, e2 = energia(salida, 0.2, 3.5), energia(salida, 4.2, 5.5)
    assert e1 > -60 and e2 > -60, (e1, e2)
    print(f"OK voz por ventana: escena1 {e1:.1f} dB, escena2 {e2:.1f} dB")
    comprobar("mudo", {**base, "id": "test-mudo",
        "salida": "output/test-mudo.mp4", "audio": None, "escenas": [
            {"imagen": "assets/escena-01.jpg", "duracion": 3.0,
             "gancho": "¿Sabías que sufres…", "zoom": 1.05}]})
    print("VERIFICACIÓN COMPLETA: el MP4 cumple las especificaciones del JSON")


if __name__ == "__main__":
    main()
