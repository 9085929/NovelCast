"""Local CosyVoice2 backend used by NovelCast."""
from functools import lru_cache
import os
from pathlib import Path
import sys
import tempfile
from uuid import uuid4


def model_directory():
    root = Path(__file__).resolve().parents[1]
    return Path(os.environ.get("COSYVOICE_MODEL_DIR", root / "pretrained_models" / "CosyVoice2-0.5B")).resolve()


@lru_cache(maxsize=1)
def _model(directory):
    if not (directory / "cosyvoice2.yaml").is_file():
        raise FileNotFoundError(f"CosyVoice2 checkpoint unavailable at {directory}. Set COSYVOICE_MODEL_DIR.")
    local_matcha = Path(__file__).resolve().parents[1] / "third_party" / "Matcha-TTS"
    matcha = Path(os.environ.get("COSYVOICE_MATCHA_DIR", local_matcha))
    if matcha.is_dir():
        sys.path.insert(0, str(matcha))

    import torch
    from cosyvoice.cli.cosyvoice import CosyVoice2

    return CosyVoice2(str(directory), load_jit=False, load_trt=False, fp16=torch.cuda.is_available())


def generate_tts(filename, lines):
    """Render spoken text with a speaker reference and optional delivery guidance."""
    model = _model(model_directory())

    import torch
    import torchaudio

    speech = []
    for line in lines:
        reference = str(line["音频路径"])
        if guidance := line.get("语气指导"):
            chunks = model.inference_instruct2(line["内容"], guidance, reference, stream=False)
        elif line.get("语言") == "en" and not line.get("英文参考"):
            chunks = model.inference_cross_lingual(line["内容"], reference, stream=False)
        else:
            chunks = model.inference_zero_shot(line["内容"], line["ASR文本"], reference, stream=False)
        audio = [chunk["tts_speech"] for chunk in chunks]
        if not audio:
            raise RuntimeError(f"CosyVoice2 emitted no speech for voice {line['语音ID']}")
        speech.extend(audio)
        speech.append(torch.zeros((1, int(model.sample_rate * 0.3))))
    if not speech:
        raise ValueError("The script has no spoken lines.")
    destination = Path(tempfile.gettempdir()) / f"novelcast-{uuid4().hex}.wav"
    torchaudio.save(str(destination), torch.cat(speech, dim=1), model.sample_rate)
    return destination
