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


def generar_imagen(e, destino, w, h, manifiesto=None):
    """El renderizador piensa la imagen de impacto desde el JSON.

    Lee descripcion_visual, palabra_gancho, efecto y el vector de color;
    compone un sujeto grande y de alto contraste sobre pergamino, formas
    amplias y gradientes suaves, sin micro-patrones. El ojo es solo un
    motivo más, no la plantilla.
    """
    from PIL import Image, ImageDraw
    m = manifiesto or {}
    desc = (e.get("descripcion_visual") or "").lower()
    gancho = (e.get("palabra_gancho") or "").lower()
    efecto = (e.get("efecto") or "").lower()
    texto = desc + " " + gancho + " " + efecto
    def rgb(hexv, defecto):
        try:
            v = hexv.lstrip("#"); return tuple(int(v[i:i+2], 16) for i in (0, 2, 4))
        except Exception:
            return defecto
    vec = m.get("vector_495_puente") or {}
    crema = (244, 239, 230); azul = (35, 34, 104)
    ambar = rgb((vec.get("origen") or {}).get("hex", ""), (160, 115, 81))
    lima = rgb((vec.get("destino") or {}).get("hex", ""), (210, 250, 27))
    dorado = (232, 174, 13)
    img = Image.new("RGB", (w, h), crema)
    d = ImageDraw.Draw(img, "RGBA")
    oscuro = any(k in texto for k in ("noche", "medianoche", "alarma", "miedo",
                                      "desincron", "desgaste", "pulsacion"))
    fondo = azul if oscuro else crema
    for y in range(h):
        t = y / h
        c = tuple(int(fondo[i] + (ambar[i]-fondo[i]) * t * 0.30) for i in range(3))
        d.line([(0, y), (w, y)], fill=c)
    cx, cy = w//2, h//2
    # Resplandor de impacto detrás del sujeto
    for r in range(560, 120, -40):
        d.ellipse([cx-r, cy-r, cx+r, cy+r], fill=lima+(14,))
    tinta = crema if oscuro else azul
    if any(k in texto for k in ("cerebro", "supraquiasm", "hipotálamo", "núcleo",
                                 "mente", "prefrontal", "amígdala", "neuro")):
        d.ellipse([cx-440, cy-400, cx+440, cy+400], outline=tinta, width=30)
        d.arc([cx-320, cy-300, cx+60, cy+80], 90, 330, fill=ambar, width=18)
        d.arc([cx-40, cy-80, cx+340, cy+300], 270, 150, fill=ambar, width=18)
        d.ellipse([cx-100, cy-60, cx+100, cy+140], fill=lima)
    elif any(k in texto for k in ("vela", "faro", "luz azul", "pantalla")):
        d.polygon([(cx, cy-560), (cx+560, cy+260), (cx-560, cy+260)], fill=ambar+(120,))
        d.rectangle([cx-80, cy-60, cx+80, cy+560], fill=tinta)
        d.ellipse([cx-60, cy-300, cx+60, cy-80], fill=dorado)
    elif any(k in texto for k in ("reloj de arena", "engranaje", "jet lag",
                                   "hígado", "intestino", "deuda")):
        d.polygon([(cx-340, cy-560), (cx+340, cy-560), (cx, cy)], outline=ambar, width=26)
        d.polygon([(cx-340, cy+560), (cx+340, cy+560), (cx, cy)], outline=ambar, width=26)
        d.line([(cx, cy-420), (cx, cy+300)], fill=dorado, width=14)
        d.ellipse([cx-140, cy+260, cx+140, cy+520], fill=ambar+(220,))
    elif any(k in texto for k in ("amanecer", "solar", "exhala", "sincron",
                                   "calma", "respira", "dormir", "sueño")):
        d.ellipse([cx-360, cy-360, cx+360, cy+360], fill=lima+(230,))
        d.ellipse([cx-220, cy-220, cx+220, cy+220], fill=dorado+(240,))
        d.rectangle([0, cy+360, w, h], fill=azul+(240,))
        d.arc([cx-300, cy-120, cx+300, cy+300], 20, 160, fill=azul, width=20)
    elif any(k in texto for k in ("emblema", "circular", "recorri", "sello")):
        for r, col in ((440, tinta), (350, ambar), (260, lima)):
            d.ellipse([cx-r, cy-r, cx+r, cy+r], outline=col, width=22)
        d.ellipse([cx-80, cy-80, cx+80, cy+80], fill=lima)
    elif any(k in texto for k in ("rostro", "ojos", "cara", "mirada", "reloj interno")):
        d.ellipse([cx-400, cy-580, cx+400, cy+580], fill=azul+(245,))
        for dx in (-180, 180):
            d.ellipse([cx+dx-120, cy-210, cx+dx+120, cy+30], fill=crema)
            d.ellipse([cx+dx-50, cy-140, cx+dx+50, cy-40], fill=(20, 16, 31))
        d.arc([cx-200, cy+120, cx+200, cy+440], 20, 160, fill=crema, width=20)
    elif any(k in texto for k in ("corazón", "pecho", "pulso", "sangre")):
        d.ellipse([cx-360, cy-380, cx-20, cy-40], fill=(178, 34, 52, 240))
        d.ellipse([cx+20, cy-380, cx+360, cy-40], fill=(178, 34, 52, 240))
        d.polygon([(cx-330, cy-160), (cx+330, cy-160), (cx, cy+520)], fill=(178, 34, 52, 240))
        d.line([(cx-420, cy), (cx-160, cy), (cx-60, cy-180), (cx+60, cy+180),
                (cx+160, cy), (cx+420, cy)], fill=lima, width=18)
    else:  # impacto abstracto desde la palabra gancho
        d.ellipse([cx-440, cy-440, cx+440, cy+440], fill=azul+(215,))
        d.ellipse([cx-300, cy-300, cx+300, cy+300], fill=ambar+(215,))
        d.ellipse([cx-150, cy-150, cx+150, cy+150], fill=lima)
    # Textura de pergamino envejecido: manchas amplias, borde quemado
    # suave y marco ornamental de grabado, sin micro-patrones.
    import random
    rng = random.Random(hash(desc) & 0xffff)
    for _ in range(46):
        x, y = rng.uniform(0, w), rng.uniform(0, h)
        r = rng.uniform(90, 340)
        tono = rng.choice([(160, 115, 81), (232, 174, 13), (120, 84, 52)])
        d.ellipse([x-r, y-r*0.7, x+r, y+r*0.7], fill=tono+(16,))
    for inset, ancho in ((34, 5), (52, 2), (86, 3)):
        d.rectangle([inset, inset, w-inset, h-inset],
                    outline=(92, 64, 38, 210), width=ancho)
    for x, y in ((86, 86), (w-86, 86), (86, h-86), (w-86, h-86)):
        d.ellipse([x-26, y-26, x+26, y+26], outline=(92, 64, 38, 220), width=4)
        d.ellipse([x-8, y-8, x+8, y+8], fill=(160, 115, 81, 220))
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
        if e.get("descripcion_visual"):
            ruta = None  # la imagen de impacto se piensa desde el JSON
        elif ruta and not (ROOT / ruta).exists():
            ruta = None
        if not ruta:
            destino = ROOT / "assets" / f"generada-{i+1:02d}.jpg"
            generar_imagen(e, destino, w, h, m)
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
        # Textura y animación de la casa: grabado anatómico sobre
        # pergamino envejecido, resplandor dorado que respira, destellos
        # violetas, viñeta y grano suave, como las piezas de referencia.
        base += (",curves=r='0/0.08 0.5/0.58 1/1':g='0/0.05 0.5/0.52 1/0.96'"
                 ":b='0/0.02 0.5/0.42 1/0.82'"
                 ",eq=saturation=1.18:contrast=1.08:brightness=0.02"
                 f",split[a{i}][b{i}];[b{i}]gblur=sigma=42"
                 ",eq=brightness=0.10:saturation=1.35"
                 f"[g{i}];[a{i}][g{i}]blend=all_mode=screen:all_opacity=0.38"
                 ",vignette=angle=PI/4.2"
                 ",noise=alls=5:allf=t+u"
                 ",unsharp=5:5:0.55:5:5:0.0"
                 f",fade=t=in:st=0:d=0.45,fade=t=out:st={max(0, dur-0.45):.2f}:d=0.45")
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
