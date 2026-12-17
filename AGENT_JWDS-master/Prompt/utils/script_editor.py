"""Edit the saved script and reuse audio for unchanged scenes."""

from collections import defaultdict
from hashlib import sha256
import json
from pathlib import Path
import shutil
import subprocess
import tempfile
import uuid


def select_line(script, scene_index, line_index):
    if scene_index is None or line_index is None:
        raise ValueError("Select a scene and line first.")
    return script["剧本"][scene_index]["场景剧本"][line_index]


def replace_line(script, scene_index, line_index, text):
    select_line(script, scene_index, line_index)
    scenes = list(script["剧本"])
    scene = scenes[scene_index]
    lines = list(scene["场景剧本"])
    lines[line_index] = {**lines[line_index], "内容": text}
    scenes[scene_index] = {**scene, "场景剧本": lines}
    return {**script, "剧本": scenes}


def display_script(script):
    english = script.get("语言") == "en"
    sections = []
    for index, scene in enumerate(script["剧本"], 1):
        number = scene.get("场景", index)
        heading = f"Scene {number}" if english else f"场景：{number}"
        labels = []
        for line in scene.get("场景剧本", []):
            role = line.get("角色") or ""
            if english and role == "旁白":
                role = "Narrator"
            separator = ": " if english else "："
            labels.append(f"{role}{separator}{line.get('内容', '')}")
        sections.append("\n".join([heading, *labels]))
    return ("\n" + "-" * 75 + "\n").join(sections)


def scene_audio_plan(lines, folder):
    scenes = defaultdict(list)
    for line in lines:
        scenes[line["场景索引"]].append(line)
    plan = []
    for index, scene in scenes.items():
        signature = []
        for line in scene:
            reference = Path(line["音频路径"])
            details = reference.stat()
            signature.append([line, details.st_size, details.st_mtime_ns])
        digest = sha256(json.dumps(signature, sort_keys=True, ensure_ascii=False).encode()).hexdigest()
        plan.append((folder / f"scene-{index}-{digest}.wav", scene))
    return plan


def discard_scene_audio(folder):
    if folder is None:
        return
    folder = Path(folder)
    if folder.parent == Path(tempfile.gettempdir()) and folder.name.startswith("novelcast-scenes-"):
        shutil.rmtree(folder, ignore_errors=True)


def render_scene(target, lines, synthesize):
    source = Path(synthesize("novelcast_scene", lines))
    try:
        with tempfile.NamedTemporaryFile(dir=target.parent, suffix=".wav", delete=False) as stream:
            pending = Path(stream.name)
        try:
            shutil.copyfile(source, pending)
            pending.replace(target)
        finally:
            pending.unlink(missing_ok=True)
    finally:
        source.unlink(missing_ok=True)


def join_scene_audio(plan, filename, output):
    stem = Path(filename or "output").stem[:100] or "output"
    destination = output / f"{stem}_{uuid.uuid4().hex}.wav"
    with tempfile.NamedTemporaryFile(
        mode="w", encoding="ascii", dir=plan[0][0].parent, suffix=".ffconcat", delete=False,
    ) as playlist:
        entries = Path(playlist.name)
        for path, _ in plan:
            playlist.write(f"file {path.name}\n")
    try:
        subprocess.run([
            "ffmpeg", "-nostdin", "-v", "error", "-f", "concat", "-safe", "1",
            "-i", str(entries), "-map", "0:a:0", "-c:a", "copy", str(destination),
        ], check=True, timeout=120, capture_output=True)
    except Exception:
        destination.unlink(missing_ok=True)
        raise
    finally:
        entries.unlink(missing_ok=True)
    return destination
