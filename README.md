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

## Installation

Install the required dependencies:

```bash
conda create -n <your env name> python=3.10
conda activate <your env name>
pip install -r requirements.txt
```

## Quickstart

- For Ollama users, you need to download the corresponding model and change the model in `ollama.generate` in the `utils.chat` file. Here is an example:

```python
ollama.generate(model="qwen2.5:72b-instruct", prompt=prompt_text, options={"num_ctx": 30720,"num_predict":-1})
```

- For users of other api services, you need to fill in the `api_key` and `base_url` in `utils.chat`.

```python
client = OpenAI(api_key="", base_url="")
```

- Then run the script:
  Ensure your raw novel content is saved in `.txt` format and placed within the respective chapter folder (e.g., `1-第一章/原著-白话.txt`).
  Use the `-c` argument to specify the chapter number(s) you want to process.

```bash
python getScriptRes.py -c 1
# To process multiple chapters simultaneously: python getScriptRes.py -c 1 2 3
```

You'll get the generated manuscript files (including the structured script, emotional annotations, and role-voice mapping) in your corresponding output directory (e.g., `gen_teenagers`).

For the audio generation section, this project utilizes CosyVoice 2 in zero-shot mode for multi-character speech synthesis based on extracted voice references. After the script is successfully generated, run the audio synthesis script:

```bash
python getAudio.py
```

The final synthesized audio files will be saved in the same output directory as your generated scripts.

## Limitations

The current Text-to-Speech engine is limited in handling extreme vocal performances (e.g., intense shouting, crying, or subtle whispering), and the system lacks ambient sound effects. Future work will focus on enhancing the synthesis engine’s performative extremes and integrating automated Foley generation to realize a fully autonomous, highly immersive audio production pipeline.

## Appreciation

- [CosyVoice](https://github.com/FunAudioLLM/CosyVoice) for the core text-to-speech synthesis and zero-shot voice cloning capabilities.
- [MetaGPT](https://github.com/geekan/MetaGPT) for inspiring the Multi-Agent collaboration workflow.
- Thanks to the LLM API providers (e.g., Alibaba Qwen, Google Gemini, DeepSeek) for powering the complex reasoning and script generation backbone.
