# NovelCast

NovelCast uses semantic voice casting to give characters consistent voices across chapters. It matches character descriptions to reference recordings and reuses those assignments when characters return. The wider pipeline adapts novels into multi-character audio dramas for children, teenagers, and adults.

## Run the production studio locally

Clone the runnable release and open NovelCast in a browser on your own machine.

```bash
git clone --branch reproducible-novelcast --single-branch https://github.com/9085929/NovelCast.git
cd NovelCast
python3.10 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements-repro.txt
python app.py
```

Open [http://127.0.0.1:7860](http://127.0.0.1:7860). The Production Studio supports chapter analysis, scene plans, character profiles, script generation, reference voice audition, line editing and audio rendering. The Playback tab organizes local chapter audio by novel and audience edition. In **Load saved research outputs**, choose both JSON files from `examples/zh` or `examples/en` and select **Load script and cast**. Install CosyVoice2 and FFmpeg for synthesis. Generating a new chapter requires a configured text model.

[Detailed setup, research workflow, and verification results](docs/REPRODUCIBILITY.md).

[Original evaluation rubric and commands for recalculating the paper tables](evaluation/README.md).

[Online system demonstration](https://www.ai4reading.top/#/novel-tts).

## Semantic Voice Casting

![NovelCast voice casting workflow, from a character description and reference voice library to a persistent voice assignment and synthesized audio](pic/semantic_voice_casting.png)

1. **Build voice profiles.** An LLM derives a target voice profile from each character description. Target profiles and reference recordings share six attributes covering gender, age, pitch, vocal weight, warmth, and texture.
2. **Match characters to reference voices.** The Casting Director compares target and reference profiles in the shared attribute space and assigns a reference voice to each new character.
3. **Reuse voices across chapters.** A persistent casting history records character-to-voice assignments so recurring characters retain the same voice. CosyVoice2 synthesizes the script using the selected reference recordings. The script also records utterance-level delivery annotations.

## End-to-End Framework

![NovelCast framework showing audience-constrained narrative planning, state-aware script generation, and continuity refinement and audio preparation](pic/novelcast_framework.png)

NovelCast first produces scene plans and character profiles for the selected audience. It then drafts and revises dialogue and narration scene by scene, carrying context from one scene to the next. During audio preparation, it refines continuity across scenes, annotates each utterance for delivery, and casts character voices before synthesis.

## Limitations

The current Text-to-Speech engine is limited in handling extreme vocal performances (e.g., intense shouting, crying, or subtle whispering), and the system lacks ambient sound effects. Future work will focus on enhancing the synthesis engine’s performative extremes and integrating automated Foley generation to realize a fully autonomous, highly immersive audio production pipeline.

## Appreciation

- [CosyVoice](https://github.com/FunAudioLLM/CosyVoice) for the core text-to-speech synthesis and zero-shot voice cloning capabilities.
- [MetaGPT](https://github.com/geekan/MetaGPT) for inspiring the Multi-Agent collaboration workflow.
- Thanks to the LLM API providers (e.g., Alibaba Qwen, Google Gemini, DeepSeek) for powering the complex reasoning and script generation backbone.
