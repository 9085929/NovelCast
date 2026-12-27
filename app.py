"""Run the NovelCast research pipeline and edit the resulting audio drama locally."""
from copy import deepcopy
from importlib import import_module
import os
from pathlib import Path
import re
import shutil
import sys
import tempfile

import gradio as gr

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT / "CosyVoice-main"))
sys.path.insert(0, str(ROOT / "AGENT_JWDS-master" / "Prompt"))

from getAudio import load_json, load_voices, preview_line, render_script
from getScriptRes import AUDIENCES, process_chapter
from utils.script_editor import display_script, replace_line

VOICES = load_voices()
LIBRARY = Path(os.environ.get("NOVELCAST_LIBRARY_DIR", ROOT / "library")).resolve()
EDITIONS = [("Children / 儿童版", "children"), ("Teen / 青少年版", "teenagers"), ("Adult / 成人版", "adults")]
AUDIO_EXTENSIONS = {".wav", ".mp3", ".flac", ".m4a", ".ogg"}
ANALYSIS_FILES = ("source.txt", "run.json", "character_history.json", "1_story_line.json",
                  "2_characters.json", "3_script_structure.json")


def read_chapter(path):
    source = Path(path)
    if source.suffix.lower() == ".pdf":
        import fitz

        with fitz.open(source) as pdf:
            text = "\n\n".join(page.get_text() for page in pdf)
    else:
        text = source.read_text(encoding="utf-8-sig")
    if not text.strip():
        raise ValueError("The document contains no extractable text.")
    return text


def stage_outputs(script, cast, workspace, status):
    scenes = []
    roles = []
    if script:
        scenes = [(str(scene.get("场景", index + 1)), index)
                  for index, scene in enumerate(script["剧本"])]
        roles = list(dict.fromkeys(line["角色"] for scene in script["剧本"]
                                   for line in scene["场景剧本"]))
    if cast:
        pairs = cast["角色声音配对"]
        known = {pair["角色名称"] for pair in pairs}
        pairs.extend({"角色名称": role, "配对声音": None, "理由": "Manual assignment"}
                     for role in roles if role not in known)
    return (script, cast, str(workspace), display_script(script) if script else "",
            gr.Dropdown(choices=scenes, value=0 if scenes else None),
            gr.Dropdown(choices=roles, value=roles[0] if roles else None), status)


def analyze_document(path, audience, language):
    if not path:
        raise gr.Error("Upload a TXT file or a PDF with extractable text.")
    workspace = Path(tempfile.mkdtemp(prefix="novelcast-local-"))
    try:
        text = read_chapter(path)
        source = workspace / "source.txt"
        source.write_text(text, encoding="utf-8")
        process_chapter(source, workspace, audience=audience, language=language,
                        pipeline="paper", stop_after="analysis")
        info = [load_json(workspace / name) for name in ANALYSIS_FILES[-3:]]
        return (*stage_outputs(None, None, workspace, "Analysis complete. Generate the script next."),
                text, *info, None, None)
    except Exception as exc:
        shutil.rmtree(workspace, ignore_errors=True)
        raise gr.Error(str(exc)) from exc


def generate_script_stage(workspace):
    if not workspace or not (Path(workspace) / "run.json").is_file():
        raise gr.Error("Analyze the uploaded chapter first.")
    workspace = Path(workspace)
    target = Path(tempfile.mkdtemp(prefix="novelcast-local-"))
    try:
        metadata = load_json(workspace / "run.json")
        for name in ANALYSIS_FILES:
            shutil.copyfile(workspace / name, target / name)
        script = process_chapter(target / "source.txt", target, audience=metadata["audience"],
                                 language=metadata["language"], pipeline="paper", stop_after="script")
        return (*stage_outputs(script, None, target, "Script ready. Assign character voices next."), None, None)
    except Exception as exc:
        shutil.rmtree(target, ignore_errors=True)
        raise gr.Error(str(exc)) from exc


def cast_script_stage(script, workspace):
    if not script or not workspace or not (Path(workspace) / "2_characters.json").is_file():
        raise gr.Error("Generate a script from an analyzed document first.")
    workspace = Path(workspace)
    try:
        metadata = load_json(workspace / "run.json")
        agents = import_module(AUDIENCES[metadata["audience"]])
        characters = load_json(workspace / "2_characters.json")
        cast = agents.Role_Voice_Map(characters, script, global_history={})
        return (*stage_outputs(script, cast, workspace, "Voices assigned. Preview or render the audio."),
                None, None)
    except Exception as exc:
        raise gr.Error(str(exc)) from exc


def load_document(archived_script, archived_cast):
    workspace = Path(tempfile.mkdtemp(prefix="novelcast-local-"))
    try:
        if archived_script and archived_cast:
            script = load_json(archived_script)
            cast = load_json(archived_cast)
        else:
            raise ValueError("Supply both archived JSON files.")
        if not script["剧本"]:
            raise ValueError("The script contains no scenes.")
        return (*stage_outputs(script, cast, workspace, "Loaded saved script and voices."),
                "", None, None, None, None, None)
    except Exception as exc:
        shutil.rmtree(workspace, ignore_errors=True)
        raise gr.Error(str(exc)) from exc


def choose_scene(script, scene):
    if script is None or scene is None:
        return gr.Dropdown(choices=[], value=None), "", ""
    lines = script["剧本"][scene]["场景剧本"]
    choices = [(f"{index + 1}. {line['角色']}", index) for index, line in enumerate(lines)]
    text, guidance = choose_line(script, scene, 0 if choices else None)
    return gr.Dropdown(choices=choices, value=0 if choices else None), text, guidance


def choose_line(script, scene, line):
    if script is None or scene is None or line is None:
        return "", ""
    selected = script["剧本"][scene]["场景剧本"][line]
    return selected["内容"], selected.get("语气指导", "")


def save_line(script, scene, line, text, guidance):
    if script is None or scene is None or line is None or not text.strip():
        raise gr.Error("Select a line and enter some text.")
    script = replace_line(script, scene, line, text.strip())
    script["剧本"][scene]["场景剧本"][line]["语气指导"] = guidance.strip()
    return script, display_script(script), "Line saved."


def current_voice(cast, role):
    for pair in (cast or {}).get("角色声音配对", []):
        if pair["角色名称"] == role:
            return pair["配对声音"]
    return None


def voice_sample(voice):
    if voice in VOICES:
        return VOICES[voice]["音频路径"], voice.replace("_", " · ")
    return None, ""


def casting_reason(cast, role):
    for pair in (cast or {}).get("角色声音配对", []):
        if pair["角色名称"] == role:
            return pair.get("理由", "")
    return ""


def save_voice(cast, role, voice):
    if cast is None or role is None or voice not in VOICES:
        raise gr.Error("Select a character and an available voice.")
    cast = deepcopy(cast)
    for pair in cast["角色声音配对"]:
        if pair["角色名称"] == role:
            pair["配对声音"] = voice
            pair["理由"] = "Manual assignment"
            return cast, f"Voice updated for {role}.", pair["理由"]
    raise gr.Error("Character not found.")


def play_line(script, cast, scene, line, text, guidance):
    if not cast or scene is None or line is None or not text.strip():
        raise gr.Error("Assign character voices and select a line to preview.")
    try:
        current = replace_line(script, scene, line, text.strip())
        current["剧本"][scene]["场景剧本"][line]["语气指导"] = guidance.strip()
        return str(preview_line(current, cast, scene, line, VOICES, expressive=True))
    except Exception as exc:
        raise gr.Error(str(exc)) from exc


def render(script, cast, workspace):
    if workspace is None or not cast:
        raise gr.Error("Assign character voices before rendering.")
    try:
        output, details = render_script(script, cast, workspace, VOICES, expressive=True)
    except Exception as exc:
        raise gr.Error(str(exc)) from exc
    status = (f"Synthesized {len(details['regenerated_utterances'])} utterances "
              f"(scene and line {details['regenerated_utterances']}). "
              f"Reused {details['reused_utterances']} utterances. "
              f"Elapsed {details['seconds']} s.")
    return str(output), status


def library_titles():
    if not LIBRARY.is_dir():
        return []
    return sorted(path.name for path in LIBRARY.iterdir() if path.is_dir() and not path.is_symlink())


def library_path(*parts):
    if any(not part or part in {".", ".."} or any(c in part for c in '/\\:<>|"?*') for part in parts):
        raise gr.Error("Use a simple title and chapter name without path characters.")
    path = LIBRARY.joinpath(*parts).resolve()
    if not path.is_relative_to(LIBRARY):
        raise gr.Error("The audio must be within the local library.")
    return path


def library_chapters(title, edition):
    folder = library_path(title, edition) if title and edition in AUDIENCES else None
    chapters = []
    if folder and folder.is_dir():
        entries = sorted(folder.iterdir(), key=lambda p: [int(part) if part.isdigit() else part.casefold()
                                                          for part in re.split(r"(\d+)", p.name)])
        chapters = [(p.stem, p.name) for p in entries
                    if not p.is_symlink() and p.is_file() and p.suffix.lower() in AUDIO_EXTENSIONS
                    and p.stat().st_size]
    return gr.Dropdown(choices=chapters, value=None), None


def play_chapter(title, edition, chapter):
    if not title or edition not in AUDIENCES or not chapter:
        return None
    path = library_path(title, edition, chapter)
    if path.suffix.lower() not in AUDIO_EXTENSIONS or not path.is_file() or not path.stat().st_size:
        raise gr.Error("Chapter audio is unavailable.")
    return str(path)


def publish_chapter(audio, title, edition, chapter):
    if not audio or edition not in AUDIENCES:
        raise gr.Error("Render audio and select an audience edition first.")
    title = (title or "").strip()
    chapter = (chapter or "").strip()
    if not chapter:
        raise gr.Error("Enter a chapter name.")
    path = library_path(title, edition, chapter + ".wav")
    path.parent.mkdir(parents=True, exist_ok=True)
    try:
        with tempfile.TemporaryDirectory(dir=path.parent) as folder:
            pending = Path(folder) / "chapter.wav"
            shutil.copyfile(audio, pending)
            path.open("xb").close()
            try:
                pending.replace(path)
            except OSError:
                path.unlink(missing_ok=True)
                raise
    except FileExistsError as exc:
        raise gr.Error("That chapter name already exists in this edition.") from exc
    return f"Saved {path.stem} in the local playback library.", gr.Dropdown(choices=library_titles(),
                                                                            value=title)


with gr.Blocks(title="NovelCast") as app:
    gr.Markdown("# NovelCast")
    with gr.Tab("Production Studio / 制作台"):
        script_state = gr.State()
        cast_state = gr.State()
        workspace_state = gr.State()
        with gr.Row():
            novel = gr.File(label="Novel / 小说 (TXT or PDF)", file_types=[".txt", ".pdf"], type="filepath")
            audience = gr.Radio(EDITIONS, value="teenagers", label="Audience / 受众")
            language = gr.Radio([("Auto / 自动", "auto"), ("中文", "zh"), ("English", "en")],
                                value="auto", label="Document language / 文档语言")
        with gr.Row():
            analyze_button = gr.Button("Analyze chapter / 分析内容", variant="primary")
            script_button = gr.Button("Generate script / 生成剧本")
            cast_button = gr.Button("Assign character voices / 角色配音")
        with gr.Accordion("Load saved research outputs / 加载研究产物", open=False):
            archived_script = gr.File(label="Script JSON", file_types=[".json"], type="filepath")
            archived_cast = gr.File(label="Cast JSON", file_types=[".json"], type="filepath")
            load_button = gr.Button("Load script and cast / 加载剧本与音色")
        status = gr.Markdown()
        with gr.Accordion("Source and analysis / 原文与分析", open=False):
            source = gr.Textbox(label="Source text / 原文", lines=6, interactive=False)
            story = gr.JSON(label="Storyline / 故事线")
            characters = gr.JSON(label="Character profiles / 角色档案")
            outline = gr.JSON(label="Scene plan / 场景大纲")
        full_script = gr.Textbox(label="Script / 剧本", interactive=False, lines=12)
        with gr.Row():
            scene = gr.Dropdown(label="Scene / 场景")
            line = gr.Dropdown(label="Line / 台词")
        line_text = gr.Textbox(label="Dialogue or narration / 对白或旁白", lines=3)
        guidance = gr.Textbox(label="Delivery / 语气指导")
        with gr.Row():
            save_button = gr.Button("Save line / 保存台词")
            preview_button = gr.Button("Preview line / 试听台词")
        preview = gr.Audio(label="Line preview / 台词试听")
        with gr.Row():
            role = gr.Dropdown(label="Character / 角色")
            voice = gr.Dropdown(label="Reference voice / 参考音色", choices=list(VOICES))
        reason = gr.Textbox(label="Casting reason / 推荐理由", interactive=False)
        attributes = gr.Textbox(label="Reference voice attributes / 音色属性", interactive=False)
        reference_audio = gr.Audio(label="Reference sample / 音色试听", interactive=False)
        voice_button = gr.Button("Save voice / 保存音色")
        render_button = gr.Button("Generate or update audio / 生成或更新音频", variant="primary")
        final_audio = gr.Audio(label="Audio drama / 音频剧", type="filepath", interactive=False)
        with gr.Accordion("Save to local playback library / 保存到播放库", open=False):
            novel_name = gr.Textbox(label="Novel title / 小说名称")
            chapter_name = gr.Textbox(label="Chapter name / 章节名")
            save_edition = gr.Dropdown(EDITIONS, value="teenagers", label="Edition / 版本")
            publish_button = gr.Button("Save chapter / 保存章节")
    with gr.Tab("Playback / 播放"):
        with gr.Row():
            title = gr.Dropdown(choices=library_titles(), label="Novel / 小说")
            edition = gr.Dropdown(EDITIONS, value="teenagers", label="Edition / 版本")
            chapter = gr.Dropdown(label="Chapter / 章节")
        refresh_button = gr.Button("Refresh library / 刷新播放库")
        chapter_audio = gr.Audio(label="Chapter audio / 章节音频", interactive=False)
        gr.Markdown("Place chapter audio in the local library under the novel and audience edition. "
                    "可按小说名称和受众版本整理本地章节音频。")

    stage = [script_state, cast_state, workspace_state, full_script, scene, role, status]
    analysis = [source, story, characters, outline]
    audio_outputs = [preview, final_audio]
    analyze_button.click(analyze_document, [novel, audience, language], stage + analysis + audio_outputs)
    script_button.click(generate_script_stage, workspace_state, stage + audio_outputs)
    cast_button.click(cast_script_stage, [script_state, workspace_state], stage + audio_outputs)
    load_button.click(load_document, [archived_script, archived_cast], stage + analysis + audio_outputs)
    scene.change(choose_scene, [script_state, scene], [line, line_text, guidance])
    line.change(choose_line, [script_state, scene, line], [line_text, guidance])
    role.change(current_voice, [cast_state, role], voice)
    role.change(casting_reason, [cast_state, role], reason)
    voice.change(voice_sample, voice, [reference_audio, attributes])
    save_button.click(save_line, [script_state, scene, line, line_text, guidance],
                      [script_state, full_script, status])
    preview_button.click(play_line, [script_state, cast_state, scene, line, line_text, guidance], preview,
                         concurrency_id="speech")
    voice_button.click(save_voice, [cast_state, role, voice], [cast_state, status, reason])
    render_button.click(render, [script_state, cast_state, workspace_state], [final_audio, status],
                        concurrency_id="speech")
    audience.change(lambda selected: selected, audience, save_edition)
    publish_button.click(publish_chapter, [final_audio, novel_name, save_edition, chapter_name], [status, title])
    title.change(library_chapters, [title, edition], [chapter, chapter_audio])
    edition.change(library_chapters, [title, edition], [chapter, chapter_audio])
    chapter.change(play_chapter, [title, edition, chapter], chapter_audio)
    refresh_button.click(lambda: gr.Dropdown(choices=library_titles(), value=None), outputs=title)


if __name__ == "__main__":
    app.queue().launch()
