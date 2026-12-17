# NovelCast

NovelCast uses semantic voice casting to give characters consistent voices across chapters. It matches character descriptions to reference recordings and reuses those assignments when characters return. The wider pipeline adapts novels into multi-character audio dramas for children, teenagers, and adults.

[Try the live NovelCast demo on AI4Reading](https://www.ai4reading.top/#/novel-tts).

## Semantic Voice Casting

![NovelCast voice casting workflow, from a character description and reference voice library to a persistent voice assignment and synthesized audio](pic/semantic_voice_casting.png)

1. **Build voice profiles.** An LLM derives a target voice profile from each character description. Target profiles and reference recordings share six attributes covering gender, age, pitch, vocal weight, warmth, and texture.
2. **Match characters to reference voices.** The Casting Director compares target and reference profiles in the shared attribute space and assigns a reference voice to each new character.
3. **Reuse voices across chapters.** A persistent casting history records character-to-voice assignments so recurring characters retain the same voice. CosyVoice2 synthesizes the script using the selected reference recordings and utterance-level expressive annotations.

## End-to-End Framework

![NovelCast framework showing audience-constrained narrative planning, state-aware script generation, and continuity refinement and audio preparation](pic/novelcast_framework.png)

NovelCast first produces scene plans and character profiles for the selected audience. It then drafts and revises dialogue and narration scene by scene, carrying context from one scene to the next. During audio preparation, it refines continuity across scenes, annotates each utterance for delivery, and casts character voices before synthesis.

## Reproduce the Chinese research pipeline

The research entry point uses **gemini-3-pro-preview**, the model recorded in the original source, with the original agent prompts and ordering. Google discontinued that particular preview. Live reruns require an OpenAI-compatible endpoint that serves the exact archived model ID. The client reports model errors without switching models.

Run commands from the repository root with Python 3.10. Use the reproduction dependencies for the CLI and local app. For real audio, install FFmpeg and the inference dependencies for the [bundled CosyVoice backend](CosyVoice-main/README.md). Set COSYVOICE_MODEL_DIR to the FunAudioLLM/CosyVoice2-0.5B checkpoint and COSYVOICE_MATCHA_DIR to the Matcha-TTS checkout if they are outside CosyVoice-main. If using the optional TTSFRD package, COSYVOICE_TTSFRD_DIR can point to its resource directory. The CUDA device can be selected through CUDA_VISIBLE_DEVICES.

    python -m pip install -r requirements-repro.txt
    export GEMINI_API_KEY='<your provider key>'
    export GEMINI_BASE_URL='https://your-exact-model-provider.example/v1'

For a full Chinese experiment with the original chapter corpus, use directories named by chapter number, each containing 原著-白话.txt. The script accepts any equivalent path supplied explicitly. Use a fresh output folder per audience so that global character history cannot leak across runs.

    python AGENT_JWDS-master/Prompt/getScriptRes.py       --chapters-dir path/to/JWDS --output runs/paper-zh-teenagers       --language zh --audience teenagers -c {1..20}

For children and adults, change the audience and output directory. Batch processing sorts selected chapters before running agents. The output contains the original numbered intermediate files, the run configuration and input hash, the script, the voice map, and one casting history per batch.

To synthesize a chapter, point the audio command to the folder that contains 11_script_with_emotion.json and 12_role_voice_map.json. The command can also render archived files without Gemini access.

    python CosyVoice-main/getAudio.py --run-dir 'runs/paper-zh-teenagers/1-出世与拜师'

The research corpus consists of the original Chinese chapters. The short bilingual examples below are authored integration fixtures. They do not contain the complete research corpus or the paper's archived scores.

## Bilingual generation and local editing

Generate from an English or Chinese novel directly. Language can be autodetected or set to zh or en. English instructions change the language of generated text and preserve the original agent steps and JSON schema. CosyVoice2 uses the same assigned speaker references for cross-lingual speech.

    python AGENT_JWDS-master/Prompt/getScriptRes.py       --input examples/en/novel.txt --output runs/en       --language auto --audience teenagers
    python CosyVoice-main/getAudio.py --run-dir runs/en

To try real synthesis and playback with the two saved scripts, run:

    python CosyVoice-main/getAudio.py --run-dir examples/zh --output runs/check-zh
    python CosyVoice-main/getAudio.py --run-dir examples/en --output runs/check-en

These hand-authored fixtures exercise speaker routing and audio rendering without calling the text model. For a fresh-clone audio and editing check, run python tests/check_workflow.py with FFmpeg available. Add --real to synthesize with the actual CosyVoice2 model.

Start the local UI with python app.py. Upload a TXT or PDF document, or open **Load saved research outputs** and select both archived JSON files. You can select and edit a line, preview it, or assign another reference voice to a character. **Generate or update audio** reports which scenes were rendered and which were reused. Changing the UI state does not alter the original input files.

## Limitations

The current Text-to-Speech engine is limited in handling extreme vocal performances (e.g., intense shouting, crying, or subtle whispering), and the system lacks ambient sound effects. Future work will focus on enhancing the synthesis engine’s performative extremes and integrating automated Foley generation to realize a fully autonomous, highly immersive audio production pipeline.

## Appreciation

- [CosyVoice](https://github.com/FunAudioLLM/CosyVoice) for the core text-to-speech synthesis and zero-shot voice cloning capabilities.
- [MetaGPT](https://github.com/geekan/MetaGPT) for inspiring the Multi-Agent collaboration workflow.
- Thanks to the LLM API providers (e.g., Alibaba Qwen, Google Gemini, DeepSeek) for powering the complex reasoning and script generation backbone.
