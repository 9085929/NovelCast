"""Render saved NovelCast scripts and reuse unchanged utterance audio."""
import argparse
from hashlib import sha256
import json
from pathlib import Path, PureWindowsPath
import sys
import time

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "AGENT_JWDS-master" / "Prompt"))

from cosyvoice.run_Script import generate_tts, model_directory
from utils.document_language import HAN_CHARACTERS
from utils.script_editor import join_scene_audio, render_scene

VOICE_LIBRARY = ROOT / "Timbre_Library"
VOICE_MANIFEST = ROOT / "AGENT_JWDS-master" / "Voices" / "merged_lol_data_xiyou_1028.json"
SCRIPT_FILE = "11_script_with_emotion.json"
CAST_FILE = "12_role_voice_map.json"


def load_json(path):
    return json.loads(Path(path).read_text(encoding="utf-8-sig"))


def speaker_id(role):
    role = role.strip()
    return "旁白" if role.casefold() in {"narrator", "narration", "旁白"} else role.casefold()


def reference_path(value, library):
    parts = PureWindowsPath(value.replace("/", "\\")).parts
    if "Timbre_Library" in parts:
        parts = parts[parts.index("Timbre_Library") + 1:]
    elif PureWindowsPath(value).is_absolute() or Path(value).is_absolute():
        raise ValueError(f"Reference is outside the Timbre_Library: {value}")
    path = library.joinpath(*parts).resolve()
    if not path.is_relative_to(library.resolve()):
        raise ValueError(f"Reference is outside the Timbre_Library: {value}")
    return path


def load_voices(manifest=VOICE_MANIFEST, library=VOICE_LIBRARY):
    voices = {}
    for voice, profile in load_json(manifest).items():
        for reference in profile.get("音频", []):
            path = reference_path(reference["路径"], Path(library))
            if path.is_file() and reference.get("文本"):
                voices[voice] = {"音频路径": str(path), "ASR文本": reference["文本"]}
                break
    return voices


def prepare_speech(script, cast, voices, *, expressive=False):
    mapping = {speaker_id(row["角色名称"]): row["配对声音"] for row in cast["角色声音配对"]}
    aliases = cast.get("剧本角色映射", {})
    language = script.get("语言", "zh")
    result = []
    for index, scene in enumerate(script["剧本"]):
        for line_index, line in enumerate(scene["场景剧本"]):
            content = line["内容"].strip()
            if not content:
                continue
            role = speaker_id(line["角色"])
            role = speaker_id(aliases.get(role, role))
            voice = mapping.get(role)
            if voice not in voices:
                raise ValueError(f"Assign an available reference voice to {line['角色']!r} before rendering.")
            if language == "en" and HAN_CHARACTERS.search(content):
                raise ValueError(f"Scene {index + 1} has Chinese text in an English script.")
            if language == "zh":
                content = content.replace("玄奘", "玄葬").rstrip("。！？… ，") + "。"
            utterance = {**voices[voice], "内容": content, "语音ID": voice,
                         "语言": language, "场景索引": index, "台词索引": line_index}
            if expressive and (guidance := line.get("语气指导")):
                utterance["语气指导"] = str(guidance).strip()
            result.append(utterance)
    if not result:
        raise ValueError("The script has no spoken lines.")
    return result


def _synthesize_scene(filename, lines):
    """Retain the research renderer's per-line loudness and pauses."""
    from pydub import AudioSegment
    from tempfile import NamedTemporaryFile

    segments = []
    for line in lines:
        temporary = Path(generate_tts(filename, [line]))
        try:
            speech = AudioSegment.from_wav(temporary)
            if speech.dBFS != float("-inf"):
                speech = speech.apply_gain(-20 - speech.dBFS)
            segments.extend((speech, AudioSegment.silent(duration=100, frame_rate=speech.frame_rate)))
        finally:
            temporary.unlink(missing_ok=True)
    final = sum(segments, AudioSegment.empty()).set_channels(1).set_sample_width(2)
    with NamedTemporaryFile(suffix=".wav", delete=False) as stream:
        output = Path(stream.name)
    try:
        final.export(output, format="wav")
    except Exception:
        output.unlink(missing_ok=True)
        raise
    return output


def render_script(script, cast, output, voices=None, *, synthesize=None, expressive=False):
    output = Path(output)
    output.mkdir(parents=True, exist_ok=True)
    lines = prepare_speech(script, cast, load_voices() if voices is None else voices,
                           expressive=expressive)
    render = synthesize or _synthesize_scene
    checkpoint = model_directory()
    model_file = checkpoint / "llm.pt"
    stamp = model_file.stat().st_mtime_ns if model_file.exists() else 0
    identifier = sha256(f"v2:{checkpoint}:{stamp}".encode()).hexdigest()[:16]
    cache = output / ".utterances" / identifier
    cache.mkdir(parents=True, exist_ok=True)
    changed = []
    changed_scenes = set()
    scene_labels = {}
    plan = []
    start = time.monotonic()
    for line in lines:
        utterance = line.copy()
        index = utterance.pop("场景索引")
        line_number = utterance.pop("台词索引") + 1
        label = script["剧本"][index].get("场景", index + 1)
        scene_labels[index] = label
        reference = Path(utterance["音频路径"]).stat()
        signature = [utterance, reference.st_size, reference.st_mtime_ns]
        digest = sha256(json.dumps(signature, sort_keys=True).encode()).hexdigest()
        target = cache / f"line-{digest}.wav"
        if not target.is_file():
            render_scene(target, [utterance], render)
            changed.append([label, line_number])
            changed_scenes.add(index)
        plan.append((target, [utterance]))
    final = join_scene_audio(plan, "novelcast", output)
    return final, {
        "regenerated": [label for index, label in scene_labels.items() if index in changed_scenes],
        "reused": [label for index, label in scene_labels.items() if index not in changed_scenes],
        "regenerated_utterances": changed,
        "reused_utterances": len(lines) - len(changed),
        "seconds": round(time.monotonic() - start, 2),
    }


def preview_line(script, cast, scene, line, voices, *, expressive=False):
    source = script["剧本"][scene]
    selected = {"剧本": [{**source, "场景剧本": [source["场景剧本"][line]]}],
                "语言": script.get("语言", "zh")}
    return _synthesize_scene("preview", prepare_speech(selected, cast, voices, expressive=expressive))


def tts_process(generated_script, character_voice, filenameState, output_dir):
    path, _ = render_script(generated_script, character_voice, output_dir)
    return str(path)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--run-dir", required=True, type=Path)
    parser.add_argument("--output", type=Path)
    parser.add_argument("--expressive", action="store_true", help="Use each utterance's delivery annotation.")
    parser.add_argument("--voice-manifest", type=Path, default=VOICE_MANIFEST)
    parser.add_argument("--voice-library", type=Path, default=VOICE_LIBRARY)
    args = parser.parse_args()
    try:
        audio, report = render_script(load_json(args.run_dir / SCRIPT_FILE),
                                     load_json(args.run_dir / CAST_FILE),
                                     args.output or args.run_dir,
                                     load_voices(args.voice_manifest, args.voice_library),
                                     expressive=args.expressive)
    except (OSError, RuntimeError, ValueError) as exc:
        parser.exit(1, f"NovelCast audio: {exc}\n")
    print(json.dumps({"audio": str(audio), **report}, ensure_ascii=False))


if __name__ == "__main__":
    main()
