# Run NovelCast locally

The production studio runs on your machine and opens in your browser at `http://127.0.0.1:7860`. The repository ships two short authored examples and the corresponding script and cast files. You can open these immediately and edit the lines and voices. Rendering those files requires a local CosyVoice2 checkpoint. Generating a new script also requires access to the original text model.

## 1. Clone, install, and open the studio

Use Python 3.10 and Git. For speech, use Linux or Ubuntu on WSL2 with a working FFmpeg installation. A CUDA GPU is recommended for synthesis. These commands use Bash.

```bash
git clone --branch reproducible-novelcast --single-branch https://github.com/9085929/NovelCast.git
cd NovelCast
git rev-parse HEAD
python3.10 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements-repro.txt
python app.py
```

In Windows PowerShell, create the environment with `py -3.10 -m venv .venv` and use `.venv\Scripts\python.exe -m pip install -r requirements-repro.txt` and `.venv\Scripts\python.exe app.py`. The audio environment below uses Linux commands.

Open [the local studio](http://127.0.0.1:7860) while the process is running. Use the address printed by Gradio if it selects another port.

1. Expand **Load saved research outputs**. Select `examples/zh/11_script_with_emotion.json` as **Script JSON** and `examples/zh/12_role_voice_map.json` as **Cast JSON**. Select **Load script and cast**. Repeat with `examples/en/` for the English example.
2. Select a scene and line, edit the text or delivery annotation, and choose **Save line**. Selecting a character displays the casting reason. Selecting a reference voice displays its attributes and loads its recording for audition. Choose **Save voice** to use the selection.
3. After installing the audio environment below, use **Preview line** and **Generate or update audio**. The result appears in **Audio drama** with playback and download controls. The status lists the scene and line number for each newly rendered utterance and the count of reused utterances.
4. For a new document, supply a UTF-8 TXT or text-based PDF and select an audience and document language. Choose **Analyze chapter**, then inspect the source, storyline, character profiles and scene plan. Choose **Generate script**, then **Assign character voices**. Each stage can be run again. Repeating script generation uses the current analysis and clears the previous voices and audio. Analysis and script generation use the configured text-model endpoint.

Use **Save to local playback library** after rendering, or place your existing chapter audio under `library/<novel>/<edition>/<chapter>.wav`. Edition directory names are `children`, `teenagers`, and `adults`. The Playback tab lists the available novels, editions and chapters. Set `NOVELCAST_LIBRARY_DIR` before launch to use a different folder. The online Journey to the West catalogue has its own audio assets. Supply your own copies to recreate that catalogue locally.

## 2. Enable local audio synthesis

Install FFmpeg in the Linux environment and confirm that `ffmpeg -version` works. Install the inference dependencies from the [upstream CosyVoice setup guide](https://github.com/FunAudioLLM/CosyVoice#install). Keep the inference packages in the same Python environment as the studio. Use the upstream checkout for its dependency file and Matcha-TTS submodule. Run NovelCast from this checkout so it uses the bundled inference code.

```bash
git clone https://github.com/FunAudioLLM/CosyVoice.git ../CosyVoice-deps
git -C ../CosyVoice-deps checkout 06becc8476ae40d1cb9afe8143e7311e650a301c
git -C ../CosyVoice-deps submodule update --init --recursive third_party/Matcha-TTS
mkdir -p runs
sed -E '/^(fastapi|gradio|pydantic|deepspeed|tensorrt[-a-z0-9]*)==/d' \
  ../CosyVoice-deps/requirements.txt > runs/cosyvoice-inference.txt
python -m pip install -r runs/cosyvoice-inference.txt -r requirements-repro.txt
export COSYVOICE_MATCHA_DIR="$(realpath ../CosyVoice-deps/third_party/Matcha-TTS)"
export COSYVOICE_MODEL_DIR="$PWD/CosyVoice-main/pretrained_models/CosyVoice2-0.5B"
python -c 'import os; from huggingface_hub import snapshot_download; snapshot_download("FunAudioLLM/CosyVoice2-0.5B", local_dir=os.environ["COSYVOICE_MODEL_DIR"])'
test -f "$COSYVOICE_MODEL_DIR/cosyvoice2.yaml"
```

The filtered requirements keep the studio's Gradio, FastAPI and Pydantic versions and omit optional DeepSpeed and TensorRT packages. The [CosyVoice2 checkpoint](https://huggingface.co/FunAudioLLM/CosyVoice2-0.5B) provides the weights. With multiple GPUs, use `CUDA_VISIBLE_DEVICES` to select one with available memory. Set `CUDA_VISIBLE_DEVICES=""` to use CPU inference, which is slower. Relaunch `python app.py` from this environment. The same backend is available from the CLI and needs no Gemini credentials for saved scripts.

```bash
python CosyVoice-main/getAudio.py --run-dir examples/zh --output runs/audio-zh
python CosyVoice-main/getAudio.py --run-dir examples/en --output runs/audio-en
```

The command prints the WAV path, regenerated utterance positions, reuse count and elapsed seconds. Chinese uses the zero-shot path with the selected reference and its transcript. English uses cross-lingual synthesis with the same speaker reference. The Studio and CLI flag `--expressive` use CosyVoice2 instruction conditioning for lines with a delivery annotation. Each rendered chapter is a PCM WAV. If synthesis fails with a CUDA memory error, check available memory during generation or retry on CPU.

## 3. Generate a fresh script

The released CLI uses `gemini-3-pro-preview` with temperature `0.7` and a maximum of `8192` output tokens. Google retired that checkpoint on March 9, 2026. Google documents that the old model ID subsequently routed to Gemini 3.1 Pro Preview. An endpoint returning a successful response to that ID does not establish that the original checkpoint ran. Use a provider whose checkpoint provenance you can verify. The command requires an explicit endpoint and rejects the public Google Gemini API endpoint for this retired preview. [Google's changelog](https://ai.google.dev/gemini-api/docs/changelog#03-09-2026)

If you have access to the original checkpoint through an OpenAI-compatible service, configure the key and URL in the shell before launching the studio or CLI.

```bash
read -rsp 'Provider API key: ' GEMINI_API_KEY
export GEMINI_API_KEY
export GEMINI_BASE_URL='https://your-verified-provider.example/v1'

python AGENT_JWDS-master/Prompt/getScriptRes.py \
  --input examples/zh/novel.txt --output runs/zh-teen --audience teenagers --language zh
python AGENT_JWDS-master/Prompt/getScriptRes.py \
  --input examples/en/novel.txt --output runs/en-teen --audience teenagers --language en
```

Use `children`, `teenagers`, or `adults` for the audience. `--language auto` selects Chinese or English from the document text. Use an explicit language for mixed documents. Use separate output folders for different source texts, audiences, and providers. Cache files in an existing run folder can be reused, so use a new output folder when measuring a fresh run.

## 4. Run the Chinese chapter pipeline

Prepare UTF-8 vernacular chapters using the source edition from the experiment. Each chapter has its own directory, starting with the chapter number followed by a hyphen or underscore. The CLI defaults to `原著-白话.txt`. You can specify a different common filename with `--chapter-file`.

```text
data/journey-to-the-west/
  1-出世与拜师/原著-白话.txt
  2-第二章/原著-白话.txt
  ...
  20-第二十章/原著-白话.txt
```

```bash
python AGENT_JWDS-master/Prompt/getScriptRes.py \
  --chapters-dir data/journey-to-the-west \
  --output runs/jttw-teen --language zh --audience teenagers -c {1..20}
python CosyVoice-main/getAudio.py \
  --run-dir 'runs/jttw-teen/1-出世与拜师' --output runs/jttw-audio/chapter-01
```

Chapters are processed in numerical order. Each run root has a `character_history.json` that preserves reusable voice assignments. Each chapter records the input text hash, model ID, language, chapter number, and audience in `run.json`. Retain the chapter folders and history together when resuming. Use a fresh root for another audience. The run manifest records the requested model ID. Keep separate evidence of the actual checkpoint and runtime versions for a research run.

The CLI defaults to the archived experimental stage order. Use a fresh output root and `--pipeline paper` to run the Studio's implementation of the workflow described in the paper. It passes the finalized scene ending to the next dialogue writer, checks each revision through the proofreader with a limit of five revisions per scene, and refines every adjacent pair. The previously reported experiment scores come from archived outputs.

| Files | What to inspect |
| --- | --- |
| `1_story_line.json`, `2_characters.json`, `3_script_structure.json` | Story analysis, canonical character profiles, and scene plans |
| `4_dialogue.json`, `5_narration.json`, `6_pre_script.json`, `6_5_continuity_script.json` | Drafts and scene transitions |
| `7_conflict_script.json`, `8_proofread.json`, `9_refined_script_normalized.json` | Conflict, review decisions, and revised script |
| `10_emotion.json`, `11_script_with_emotion.json`, `12_role_voice_map.json` | Delivery annotations, final script, and speaker assignments |

## 5. Check the release

```bash
python tests/check_agents.py
python tests/check_workflow.py --output runs/check
python tests/check_workflow.py --real --output runs/check-cosyvoice
```

- `check_agents.py` runs both language paths and all three audience modules with deterministic synthetic API replies. It checks the original requested model settings, both review decisions, trailing narration, character-to-reference mapping, and reuse of cached stage outputs. It also checks that all 338 voice entries resolve locally.
- `check_workflow.py` uses the two saved scripts and silent stand-in WAVs by default. It checks speaker routing and cached scenes using FFmpeg. For both samples, the first render generates scenes 1 and 2. A line edit regenerates scene 1 and reuses scene 2. A voice change for a character in both scenes regenerates both scenes.
- `--real` exercises those same files with the actual CosyVoice2 checkpoint. Record the environment, checkpoint revision and output WAV paths if you run it. The WAVs only verify the sample cases. Listener preference requires the separate protocol and study materials.

During the release audit, a fresh Python 3.10 environment passed `pip check`. The Windows local studio returned HTTP 200 at the loopback address. Both saved examples loaded and accepted line and voice edits. The six offline agent cases and both FFmpeg stand-in tests passed after a fresh public clone.

Real rendering passed for both saved scripts on Ubuntu with Python 3.10.16 and a locally installed CosyVoice2-0.5B checkpoint. A GPU attempt ran out of CUDA memory. The successful rerun used CPU inference with four threads in the existing speech environment. FFprobe confirmed six mono, 24 kHz, 16-bit PCM WAVs. Times are for these two-scene samples and include the first model load in the initial Chinese run.

| Language | Initial, scenes 1 and 2 | Line edit, only scene 1 | Voice change, scenes 1 and 2 |
| --- | ---: | ---: | ---: |
| Chinese | 88.76 s | 39.25 s | 89.54 s |
| English | 54.40 s | 25.45 s | 61.02 s |

These checks exercise the software entry points and do not validate historical model behavior or the evaluation scores.

### Current utterance-level renderer

The same two six-utterance examples passed on the Ubuntu CPU inference environment with utterance caching. Editing one line synthesized one utterance and reused five. Recasting a character who speaks in both scenes synthesized their two utterances and reused four. The Studio preview renderer also passed a separate real CosyVoice2 test with a delivery instruction in Chinese and in English. Both previews produced playable 24 kHz WAVs.

| Language | First render | One line edited | One role recast |
| --- | ---: | ---: | ---: |
| Chinese | 92.11 s | 7.22 s | 28.34 s |
| English | 62.86 s | 5.69 s | 22.33 s |

The audit corrected a missing import in the three audience modules that previously left the cast empty. It also corrected the speaker field for narration inserted after the last line of dialogue. If an older run contains an empty `12_role_voice_map.json`, use a fresh output folder or load a valid script and cast pair from a saved run.

## Paper and release scope

Use the [archived Teen Edition rubric and evaluation commands](../evaluation/README.md) to recalculate the two tables from chapter-level scores and anonymous listener judgments.

The public release provides the studio, prompts, stage runner, annotated voice library, and sample files. For a rerun comparable to the paper, the exact source edition and chapter text, historical scripts for each comparison method, original evaluator checkpoint and scoring instructions, and de-identified evaluation inputs are required. Appendix E describes the evaluation protocol. Table 2 uses chapters 1–20, an independent overall score and nine rubric scores. Table 3 reports counts of paired listener judgments by edition and dimension, including ties. The repository does not include the full evaluation inputs or historical model responses required to reproduce Tables 2 and 3. The two short examples demonstrate the software workflow.

The archived experimental CLI and the current Studio both remain available. The following table records the differences when comparing historical runs and new demonstrations.

| Paper stage | Historical CLI | Current Studio and `--pipeline paper` |
| --- | --- | --- |
| State-aware dialogue | Uses the last three dialogue lines from the previous draft. | Uses the last three utterances from the finalized previous scene. |
| Revision iterations | Applies one targeted revision to each scene marked for revision. | Reviews and revises each scene until approval or five revisions. |
| Adjacent-scene refinement | Processes the last adjacent pair before conflict escalation and review. | Processes every adjacent pair after scene review. |
| Expressive delivery | Writes delivery annotations to the script. The default audio CLI uses the selected voice and text. | The Studio uses voice, text and delivery annotations. Use `--expressive` for the audio CLI. |
| Local audio edits | The earlier release audit above used a scene cache. | The current renderer caches each utterance for both CLI and Studio. |
