"""
Servizio video per FitManager PT.
Porting da fluent-ffmpeg (Node.js) a subprocess asyncio (Python).
"""

import asyncio
import json
import logging
import os
import shutil
import tempfile
import uuid
from pathlib import Path

from app.config import settings

logger = logging.getLogger(__name__)

# ── Percorsi ──────────────────────────────────────────────────────────────────

def _ffmpeg() -> str:
    """Restituisce il path dell'eseguibile ffmpeg."""
    # Prima controlla il PATH di sistema
    if shutil.which("ffmpeg"):
        return "ffmpeg"
    # Poi usa il binario bundled di ffmpeg-static
    bundled = Path(settings.ffmpeg_path)
    if bundled.exists():
        return str(bundled)
    raise RuntimeError("ffmpeg non trovato. Installa ffmpeg o controlla ffmpeg_path in .env")


def _ffprobe() -> str:
    """Restituisce il path dell'eseguibile ffprobe (accanto a ffmpeg)."""
    if shutil.which("ffprobe"):
        return "ffprobe"
    bundled = Path(settings.ffmpeg_path).parent / "ffprobe.exe"
    if bundled.exists():
        return str(bundled)
    # Molte build di ffmpeg-static non includono ffprobe — usa ffmpeg -i invece
    return _ffmpeg()


def pt_exercises_dir() -> Path:
    p = Path(settings.pt_data_dir) / "pt_exercises"
    p.mkdir(parents=True, exist_ok=True)
    return p


def pt_thumbnails_dir() -> Path:
    p = pt_exercises_dir() / "thumbnails"
    p.mkdir(parents=True, exist_ok=True)
    return p


def pt_workouts_dir() -> Path:
    p = Path(settings.pt_data_dir) / "pt_workouts"
    p.mkdir(parents=True, exist_ok=True)
    return p


# ── Utility subprocess ────────────────────────────────────────────────────────

async def _run(*args: str) -> tuple[int, str, str]:
    """Esegue un comando ffmpeg in modo asincrono."""
    proc = await asyncio.create_subprocess_exec(
        *args,
        stdout=asyncio.subprocess.PIPE,
        stderr=asyncio.subprocess.PIPE,
    )
    stdout, stderr = await proc.communicate()
    return proc.returncode, stdout.decode(errors="replace"), stderr.decode(errors="replace")


# ── Thumbnail ─────────────────────────────────────────────────────────────────

async def extract_thumbnail(video_path: str, thumb_path: str) -> bool:
    """Estrae un frame a t=1s come JPEG. Restituisce True se riuscito."""
    code, _, err = await _run(
        _ffmpeg(), "-y",
        "-i", video_path,
        "-ss", "00:00:01",
        "-vframes", "1",
        "-vf", "scale=320:-1",
        thumb_path,
    )
    if code != 0:
        logger.warning("Thumbnail fallita: %s", err[-300:])
    return code == 0


# ── Durata video ─────────────────────────────────────────────────────────────

async def get_video_duration(video_path: str) -> int | None:
    """Restituisce la durata in secondi (intero) o None se non rilevabile."""
    code, out, _ = await _run(
        _ffmpeg(), "-i", video_path,
        "-f", "null", "-",
    )
    # ffmpeg scrive info su stderr
    code2, _, err = await _run(_ffmpeg(), "-i", video_path)
    import re
    m = re.search(r"Duration:\s*(\d+):(\d+):(\d+\.?\d*)", err)
    if m:
        h, mn, s = int(m.group(1)), int(m.group(2)), float(m.group(3))
        return int(h * 3600 + mn * 60 + s)
    return None


# ── Salva file video caricato ─────────────────────────────────────────────────

async def save_exercise_video(tmp_path: str, original_filename: str) -> dict:
    """
    Sposta il file video caricato nella cartella esercizi PT,
    genera thumbnail e rileva durata.
    Restituisce dict con video_filename, video_path, thumbnail_path, durata_secondi.
    """
    ext = Path(original_filename).suffix.lower() or ".mp4"
    filename = f"{uuid.uuid4()}{ext}"
    dest = pt_exercises_dir() / filename

    shutil.move(tmp_path, str(dest))

    thumb_name = f"{Path(filename).stem}.jpg"
    thumb_path = pt_thumbnails_dir() / thumb_name
    thumb_ok = await extract_thumbnail(str(dest), str(thumb_path))

    durata = await get_video_duration(str(dest))

    return {
        "video_filename": filename,
        "video_path": str(dest),
        "thumbnail_path": str(thumb_path) if thumb_ok else None,
        "durata_secondi": durata,
    }


# ── Rendering workout ─────────────────────────────────────────────────────────

FONT_PATH = r"C:/Windows/Fonts/arialbd.ttf"
if not os.path.exists(FONT_PATH):
    FONT_PATH = r"C:/Windows/Fonts/arial.ttf"
if not os.path.exists(FONT_PATH):
    FONT_PATH = None


def _esc(s: str) -> str:
    """Escape del testo per drawtext ffmpeg."""
    return (s or "").replace("\\", "\\\\").replace("'", "\\'").replace(":", "\\:")


def _drawtext(text: str, fontsize: int, x: str, y: str,
              color: str = "white", boxcolor: str = "black@0.65") -> str | None:
    t = _esc(text)
    if not t:
        return None
    font_part = f"fontfile='{FONT_PATH}':" if FONT_PATH else ""
    return (
        f"drawtext={font_part}text='{t}':fontcolor={color}:fontsize={fontsize}"
        f":x={x}:y={y}:box=1:boxcolor={boxcolor}:boxborderw=18"
    )


async def _create_slide(
    *,
    output_path: str,
    duration: int,
    title: str,
    subtitle: str | None = None,
    bg: str = "#0a0a1a",
    title_color: str = "white",
    sub_color: str = "#cccccc",
    title_size: int = 62,
    sub_size: int = 36,
    width: int = 1280,
    height: int = 720,
) -> None:
    mid = f"({height}/2)"
    top_y = f"{mid}-52" if subtitle else f"{mid}-{title_size // 2}"
    bot_y = f"{mid}+28"

    filters = [
        _drawtext(title, title_size, "(w-text_w)/2", top_y, title_color),
        _drawtext(subtitle, sub_size, "(w-text_w)/2", bot_y, sub_color) if subtitle else None,
    ]
    filters = [f for f in filters if f]

    if filters:
        vf_chain = ",".join(filters)
        complex_filter = f"[0:v]{vf_chain}[vout]"
        vmap = "[vout]"
    else:
        complex_filter = None
        vmap = "0:v"

    cmd = [
        _ffmpeg(), "-y",
        "-f", "lavfi", "-i", f"color=c={bg}:s={width}x{height}:d={duration}",
        "-f", "lavfi", "-i", "anullsrc=r=44100:cl=stereo",
    ]
    if complex_filter:
        cmd += ["-filter_complex", complex_filter, "-map", vmap, "-map", "1:a"]
    else:
        cmd += ["-map", "0:v", "-map", "1:a"]

    cmd += [
        "-t", str(duration), "-r", "30", "-pix_fmt", "yuv420p",
        "-c:v", "libx264", "-preset", "ultrafast", "-crf", "28",
        "-c:a", "aac", "-b:a", "128k", "-shortest",
        output_path,
    ]

    code, _, err = await _run(*cmd)
    if code != 0:
        raise RuntimeError(f"createSlide fallito: {err[-500:]}")


async def _has_audio(file_path: str) -> bool:
    _, _, err = await _run(_ffmpeg(), "-i", file_path)
    return "Audio:" in err


async def _transcode_clip(input_path: str, output_path: str, width: int = 1280, height: int = 720) -> None:
    has_audio = await _has_audio(input_path)
    audio_map = "0:a" if has_audio else "1:a"
    code, _, err = await _run(
        _ffmpeg(), "-y",
        "-i", input_path,
        "-f", "lavfi", "-i", "anullsrc=r=44100:cl=stereo",
        "-filter_complex",
        f"[0:v]scale={width}:{height}:force_original_aspect_ratio=decrease,"
        f"pad={width}:{height}:(ow-iw)/2:(oh-ih)/2:black[vout]",
        "-map", "[vout]", "-map", audio_map,
        "-r", "30", "-pix_fmt", "yuv420p",
        "-c:v", "libx264", "-preset", "ultrafast", "-crf", "26",
        "-c:a", "aac", "-b:a", "128k", "-ac", "2", "-ar", "44100",
        "-shortest",
        output_path,
    )
    if code != 0:
        raise RuntimeError(f"transcodeClip fallito: {err[-500:]}")


async def _concat_clips(clip_paths: list[str], output_path: str) -> None:
    list_file = output_path + "_list.txt"
    with open(list_file, "w", encoding="utf-8") as f:
        for p in clip_paths:
            f.write(f"file '{p.replace(chr(92), '/')}'\n")
    try:
        code, _, err = await _run(
            _ffmpeg(), "-y",
            "-f", "concat", "-safe", "0", "-i", list_file,
            "-c", "copy",
            output_path,
        )
        if code != 0:
            raise RuntimeError(f"concat fallito: {err[-500:]}")
    finally:
        try:
            os.unlink(list_file)
        except OSError:
            pass


def _rep_label(ex: dict) -> str | None:
    if ex.get("serie") and ex.get("ripetizioni"):
        return f"{ex['serie']} × {ex['ripetizioni']} rip."
    if ex.get("serie"):
        return f"{ex['serie']} serie"
    if ex.get("ripetizioni"):
        return f"{ex['ripetizioni']} ripetizioni"
    if ex.get("durata_secondi"):
        return f"{ex['durata_secondi']} sec"
    return None


async def render_workout(
    *,
    workout_id: int,
    workout_nome: str,
    cliente_nome: str,
    data_workout: str | None,
    numero_round: int,
    pausa_tra_round_secondi: int,
    testo_fine: str | None,
    esercizi: list[dict],  # dicts con esercizio_nome, video_path, serie, ripetizioni, durata_secondi, pausa_dopo_secondi, testo_istruzione
    on_done: callable,     # async callable(video_filename, video_path) da invocare a fine render
    on_error: callable,    # async callable(error_msg)
) -> None:
    """
    Rendering asincrono del workout: genera slide + clip, concatena, salva.
    Chiama on_done o on_error alla fine.
    """
    tmp_dir = tempfile.mkdtemp(prefix="fitness_render_")
    segments: list[str] = []
    nex = len(esercizi)
    num_round = max(1, numero_round)
    pausa_round = pausa_tra_round_secondi or 60

    data_part = (data_workout or "").replace("-", "") or "nodata"
    cliente_slug = cliente_nome.replace(" ", "_")
    out_filename = f"{cliente_slug}_{data_part}.mp4"
    out_dir = pt_workouts_dir()
    out_path = str(out_dir / out_filename)
    tmp_out = os.path.join(tmp_dir, out_filename)

    async def seg(name: str, fn):
        p = os.path.join(tmp_dir, name)
        await fn(p)
        segments.append(p)

    try:
        # Slide intro workout
        await seg(f"00_intro.mp4", lambda p: _create_slide(
            output_path=p, duration=5,
            title=workout_nome,
            subtitle=f"{num_round} round  ·  {nex} esercizi" if num_round > 1 else f"{nex} esercizi",
            bg="#0d1117", title_color="white", sub_color="#7dd3fc",
            title_size=58, sub_size=32,
        ))

        for r in range(num_round):
            r_label = f"Round {r + 1} / {num_round}" if num_round > 1 else None

            if num_round > 1:
                await seg(f"round_{r}_intro.mp4", lambda p, rl=r_label, ri=r: _create_slide(
                    output_path=p, duration=3,
                    title=rl, subtitle="Inizia!" if ri == 0 else "Forza!",
                    bg="#1e1b4b", title_color="#a5b4fc", sub_color="white",
                    title_size=72, sub_size=38,
                ))

            for i, ex in enumerate(esercizi):
                rep_label = _rep_label(ex)
                round_info = f"Round {r + 1}/{num_round}" if num_round > 1 else None
                subtitle = "   ·   ".join(x for x in [rep_label, round_info] if x) or None

                await seg(f"ex_intro_{r}_{i}.mp4", lambda p, en=ex["esercizio_nome"], st=subtitle: _create_slide(
                    output_path=p, duration=5,
                    title=en, subtitle=st,
                    bg="#0f172a", title_color="#fbbf24", sub_color="#94a3b8",
                    title_size=56, sub_size=30,
                ))

                await seg(f"ex_video_{r}_{i}.mp4", lambda p, vp=ex["video_path"]: _transcode_clip(vp, p))

                is_last_ex = i == nex - 1
                is_last_round = r == num_round - 1

                if not is_last_ex:
                    next_ex = esercizi[i + 1]
                    pausa_text = ex.get("testo_istruzione") or f"Prossimo: {next_ex['esercizio_nome']}"
                    pausa_sub = _rep_label(next_ex)
                    pausa_dur = ex.get("pausa_dopo_secondi") or 10
                    await seg(f"pause_{r}_{i}.mp4", lambda p, pt=pausa_text, ps=pausa_sub, pd=pausa_dur: _create_slide(
                        output_path=p, duration=pd,
                        title=pt, subtitle=ps,
                        bg="#0a0a0a", title_color="white", sub_color="#86efac",
                        title_size=44, sub_size=28,
                    ))
                elif not is_last_round:
                    next_round = r + 2
                    await seg(f"rest_{r}.mp4", lambda p, nr=next_round, ri=r, pd=pausa_round: _create_slide(
                        output_path=p, duration=pd,
                        title=f"Round {ri + 1} completato!",
                        subtitle=f"Riposa  ·  Prossimo: Round {nr} / {num_round}",
                        bg="#052e16", title_color="#4ade80", sub_color="#bbf7d0",
                        title_size=52, sub_size=30,
                    ))

        # Slide finale
        await seg("end.mp4", lambda p: _create_slide(
            output_path=p, duration=5,
            title=testo_fine or "Allenamento completato!",
            subtitle="Ottimo lavoro!",
            bg="#052e16", title_color="#4ade80", sub_color="white",
            title_size=60, sub_size=34,
        ))

        await _concat_clips(segments, tmp_out)

        # Sposta fuori da tmp (atomico) per evitare lock OneDrive su file parziali
        try:
            shutil.move(tmp_out, out_path)
        except shutil.Error:
            shutil.copy2(tmp_out, out_path)
            os.unlink(tmp_out)

        await on_done(out_filename, out_path)

    except Exception as e:
        logger.exception("Render workout %d fallito", workout_id)
        await on_error(str(e))
    finally:
        shutil.rmtree(tmp_dir, ignore_errors=True)
