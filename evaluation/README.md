# Recalculate the evaluation tables

This directory provides the original Chinese Teen Edition rubric and a Python 3.10+ command for aggregating existing evaluation records. The command uses the standard library and runs locally. See the [deployment guide](../docs/REPRODUCIBILITY.md) to produce and inspect scripts and audio.

## Table 2. Automated script scores

Score the Teen Edition versions of chapters 1 through 20 using the [archived Chinese rubric](teen_rubric_zh.txt). Supply one original chapter and its corresponding adapted script per scoring request. Keep the source labels out of the scoring input. Record those labels in the analysis CSV. Preserve the individual integer rating from 1 through 5 for every dimension. The overall rating is a separate rubric field.

The five method IDs are `single_prompt`, `no_character_modeling`, `no_revision`, `novelcast`, and `human_reference`. Use the exact chapter and script version evaluated in the original study when auditing the reported table. The human-produced adaptation is an external comparison. The public generation command implements the NovelCast workflow and does not recreate the original baseline and ablation outputs used in the study.

Export one row for each method and chapter as UTF-8 CSV with the following columns.

```text
method,chapter,narrative_complexity,creativity,emotional_resonance,plot_structure,character_development,auditory_immersion,syntactic_clarity,readability,linguistic_diversity,overall
```

Run the command from the repository root.

```bash
python evaluation/aggregate.py scripts path/to/chapter-scores.csv
```

The command checks that the file contains 20 distinct chapters for each of the five methods. It averages each metric across the 20 chapters for its method.

## Table 3. Listener preferences

Use one row per anonymous listener, shared study chapter, and dimension. Retain ties. The edition IDs are `teen` and `child`. The metric IDs are `comprehension`, `imagery`, `character_distinctiveness`, and `engagement`. Encode the observed outcome as `human`, `novelcast`, or `tie`. When the source records scores for both clips, compare the two scores for the same participant, chapter and dimension. Use the clip identity mapping from the study and record `tie` for equal scores. Resolve the source labels before aggregating. Summary totals alone cannot be used to reconstruct individual judgments.

```text
edition,listener,chapter,metric,preference
```

```bash
python evaluation/aggregate.py listeners path/to/listener-judgments.csv
```

The command checks for both editions, 10 shared chapters per edition, six Teen Edition listeners and four Child Edition listeners. It prints Human, NovelCast, Tie and Total counts. Each Teen Edition row contains 60 judgments and each Child Edition row contains 40. The same listeners evaluated multiple chapters.

## Reproduction inputs

The CSVs, original experiment scripts, and listener records are separate study materials. To independently verify the paper's quantitative results, retain the original source edition, the scored scripts and chapter-level score exports, and anonymous listener outcomes with their clip-to-method mapping. The repository supplies the software and aggregation steps. The example scripts in `examples/` are short integration examples.
