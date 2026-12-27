"""Exercise both saved workflows; --real uses CosyVoice2 instead of test audio."""
from argparse import ArgumentParser
from copy import deepcopy
from pathlib import Path
import sys
import tempfile
import wave

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "CosyVoice-main"))

from getAudio import CAST_FILE, SCRIPT_FILE, load_json, load_voices, prepare_speech, render_script
from utils.document_language import detect_document_language
from utils.script_editor import replace_line


def test_audio(filename, lines):
    with tempfile.NamedTemporaryFile(suffix=".wav", delete=False) as stream:
        output = Path(stream.name)
    with wave.open(str(output), "wb") as wav:
        wav.setparams((1, 2, 24000, 0, "NONE", "not compressed"))
        wav.writeframes(b"\0\0" * 2400 * len(lines))
    return output


def check_language(language, render_backend, root):
    fixture = ROOT / "examples" / language
    script = load_json(fixture / SCRIPT_FILE)
    cast = load_json(fixture / CAST_FILE)
    voices = load_voices()
    assert detect_document_language((fixture / "novel.txt").read_text(encoding="utf-8")) == language
    audio_lines = prepare_speech(script, cast, voices)
    assert len({line["语音ID"] for line in audio_lines}) == 3
    assert len({line["音频路径"] for line in audio_lines}) == 3

    output = root / ("cosyvoice" if render_backend is None else "stand-in") / language
    final, first = render_script(script, cast, output, voices, synthesize=render_backend)
    assert first["regenerated"] == [1, 2] and first["reused"] == []
    assert len(first["regenerated_utterances"]) == 6
    with wave.open(str(final), "rb") as wav:
        assert wav.getnframes() > 0

    replacement = "我找到船了。" if language == "zh" else "I found a boat."
    edited = replace_line(script, 0, 1, replacement)
    assert edited["剧本"][0]["场景剧本"][1]["内容"] == replacement
    _, second = render_script(edited, cast, output, voices, synthesize=render_backend)
    assert second["regenerated"] == [1] and second["reused"] == [2]
    assert second["regenerated_utterances"] == [[1, 2]]
    assert second["reused_utterances"] == 5

    updated_cast = deepcopy(cast)
    previous_ids = {row["配对声音"] for row in cast["角色声音配对"]}
    new_voice = next(voice for voice in voices if voice not in previous_ids
                     and voices[voice]["音频路径"] not in {line["音频路径"] for line in audio_lines})
    updated_cast["角色声音配对"][1]["配对声音"] = new_voice
    _, third = render_script(edited, updated_cast, output, voices, synthesize=render_backend)
    assert third["regenerated"] == [1, 2] and third["reused"] == []
    assert third["regenerated_utterances"] == [[1, 2], [2, 2]]
    assert third["reused_utterances"] == 4
    print(language, {"initial": first, "edit": second, "recast": third}, flush=True)


if __name__ == "__main__":
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("--real", action="store_true")
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    root = args.output or Path(tempfile.mkdtemp(prefix="novelcast-check-"))
    for language in ("zh", "en"):
        check_language(language, None if args.real else test_audio, root)
    print("Verification audio:", root)
