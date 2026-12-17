"""Run the NovelCast research pipeline and edit the resulting audio drama locally."""
from copy import deepcopy
from pathlib import Path
import sys
import tempfile

import gradio as gr

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT / "CosyVoice-main"))
sys.path.insert(0, str(ROOT / "AGENT_JWDS-master" / "Prompt"))

from getAudio import CAST_FILE, SCRIPT_FILE, load_json, load_voices, preview_line, render_script
from getScriptRes import process_chapter
from utils.script_editor import display_script, replace_line

VOICES = load_voices()


def load_document(path, audience, language, archived_script, archived_cast):
    workspace = Path(tempfile.mkdtemp(prefix="novelcast-local-"))
    try:
        if archived_script and archived_cast:
            script = load_json(archived_script)
            cast = load_json(archived_cast)
        elif path and not (archived_script or archived_cast):
            source = Path(path)
            if source.suffix.lower() == ".pdf":
                import fitz

                with fitz.open(source) as pdf:
                    text = "\n\n".join(page.get_text() for page in pdf)
                source = workspace / "source.txt"
                source.write_text(text, encoding="utf-8")
            process_chapter(source, workspace, audience=audience, language=language)
            script = load_json(workspace / SCRIPT_FILE)
            cast = load_json(workspace / CAST_FILE)
        else:
            raise ValueError("Upload a novel, or supply both archived JSON files.")
        if not script["剧本"]:
            raise ValueError("The script contains no scenes.")
        speakers = list(dict.fromkeys(
            line["角色"] for scene in script["剧本"] for line in scene["场景剧本"]
        ))
        pairs = cast["角色声音配对"]
        known = {pair["角色名称"] for pair in pairs}
        for speaker in speakers:
            if speaker not in known:
                pairs.append({"角色名称": speaker, "配对声音": None, "理由": "Manual assignment"})
        scenes = [(str(scene.get("场景", index + 1)), index)
                  for index, scene in enumerate(script["剧本"])]
        roles = [pair["角色名称"] for pair in pairs]
        return (
            script, cast, str(workspace), display_script(script),
            gr.Dropdown(choices=scenes, value=0),
            gr.Dropdown(choices=roles, value=roles[0] if roles else None),
            "Script ready. Select a line or a character below.",
        )
    except Exception as exc:
        raise gr.Error(str(exc)) from exc


def choose_scene(script, scene):
    if script is None or scene is None:
        return gr.Dropdown(choices=[], value=None), ""
    lines = script["剧本"][scene]["场景剧本"]
    choices = [(f"{index + 1}. {line['角色']}", index) for index, line in enumerate(lines)]
    return gr.Dropdown(choices=choices, value=0 if choices else None), lines[0]["内容"] if lines else ""


def choose_line(script, scene, line):
    return script["剧本"][scene]["场景剧本"][line]["内容"] if line is not None else ""


def save_line(script, scene, line, text):
    if script is None or scene is None or line is None or not text.strip():
        raise gr.Error("Select a line and enter some text.")
    script = replace_line(script, scene, line, text.strip())
    return script, display_script(script), "Line saved."


def current_voice(cast, role):
    for pair in (cast or {}).get("角色声音配对", []):
        if pair["角色名称"] == role:
            return pair["配对声音"]
    return None


def save_voice(cast, role, voice):
    if cast is None or role is None or voice not in VOICES:
        raise gr.Error("Select a character and an available voice.")
    cast = deepcopy(cast)
    for pair in cast["角色声音配对"]:
        if pair["角色名称"] == role:
            pair["配对声音"] = voice
            pair["理由"] = "Manual assignment"
            return cast, f"Voice updated for {role}."
    raise gr.Error("Character not found.")


def play_line(script, cast, scene, line, text):
    if scene is None or line is None or not text.strip():
        raise gr.Error("Select a line to preview.")
    try:
        current = replace_line(script, scene, line, text.strip())
        return str(preview_line(current, cast, scene, line, VOICES))
    except Exception as exc:
        raise gr.Error(str(exc)) from exc


def render(script, cast, workspace):
    if workspace is None:
        raise gr.Error("Generate or load a script first.")
    try:
        output, details = render_script(script, cast, workspace, VOICES)
    except Exception as exc:
        raise gr.Error(str(exc)) from exc
    status = (f"Regenerated scenes {details['regenerated']}. Reused scenes {details['reused']}. "
              f"Elapsed {details['seconds']} s.")
    return str(output), status


with gr.Blocks(title="NovelCast") as app:
    gr.Markdown("# NovelCast")
    script_state = gr.State()
    cast_state = gr.State()
    workspace_state = gr.State()
    with gr.Row():
        novel = gr.File(label="Novel (TXT or PDF)", file_types=[".txt", ".pdf"], type="filepath")
        audience = gr.Radio(["children", "teenagers", "adults"], value="teenagers", label="Audience")
        language = gr.Radio(["auto", "zh", "en"], value="auto", label="Document language")
    with gr.Accordion("Load saved research outputs", open=False):
        archived_script = gr.File(label="Script JSON", file_types=[".json"], type="filepath")
        archived_cast = gr.File(label="Cast JSON", file_types=[".json"], type="filepath")
    load_button = gr.Button("Generate or load script", variant="primary")
    status = gr.Markdown()
    full_script = gr.Textbox(label="Script", interactive=False, lines=12)
    with gr.Row():
        scene = gr.Dropdown(label="Scene")
        line = gr.Dropdown(label="Line")
    line_text = gr.Textbox(label="Dialogue or narration", lines=3)
    with gr.Row():
        save_button = gr.Button("Save line")
        preview_button = gr.Button("Preview line")
    preview = gr.Audio(label="Line preview")
    with gr.Row():
        role = gr.Dropdown(label="Character")
        voice = gr.Dropdown(label="Reference voice", choices=list(VOICES))
    voice_button = gr.Button("Assign voice")
    render_button = gr.Button("Generate or update audio", variant="primary")
    final_audio = gr.Audio(label="Audio drama")

    load_button.click(load_document, [novel, audience, language, archived_script, archived_cast],
                      [script_state, cast_state, workspace_state, full_script, scene, role, status])
    scene.change(choose_scene, [script_state, scene], [line, line_text])
    line.change(choose_line, [script_state, scene, line], line_text)
    role.change(current_voice, [cast_state, role], voice)
    save_button.click(save_line, [script_state, scene, line, line_text], [script_state, full_script, status])
    preview_button.click(play_line, [script_state, cast_state, scene, line, line_text], preview)
    voice_button.click(save_voice, [cast_state, role, voice], [cast_state, status])
    render_button.click(render, [script_state, cast_state, workspace_state], [final_audio, status])

if __name__ == "__main__":
    app.queue().launch()
