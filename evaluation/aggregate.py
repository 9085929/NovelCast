"""Aggregate chapter scores and listener judgments for NovelCast Tables 2 and 3."""
import argparse
from collections import Counter, defaultdict
import csv
from decimal import Decimal
import json
from pathlib import Path


SCRIPT_METHODS = ("single_prompt", "no_character_modeling", "no_revision", "novelcast", "human_reference")
SCRIPT_METRICS = (
    "narrative_complexity", "creativity", "emotional_resonance", "plot_structure",
    "character_development", "auditory_immersion", "syntactic_clarity",
    "readability", "linguistic_diversity", "overall",
)
LISTENER_METRICS = ("comprehension", "imagery", "character_distinctiveness", "engagement")
PREFERENCES = ("human", "novelcast", "tie")
AUDIENCE_COUNTS = {"teen": 6, "child": 4}


def read_rows(path, columns):
    with path.open(encoding="utf-8-sig", newline="") as stream:
        reader = csv.DictReader(stream)
        if reader.fieldnames != list(columns):
            raise ValueError(f"{path}: expected header {','.join(columns)}")
        for row in reader:
            if None in row or any(value is None or not value.strip() for value in row.values()):
                raise ValueError(f"{path}:{reader.line_num}: missing or extra CSV fields")
            yield {key: value.strip() for key, value in row.items()}


def script_scores(rows):
    results = defaultdict(dict)
    for row in rows:
        method = row["method"]
        chapter = int(row["chapter"])
        if method not in SCRIPT_METHODS or chapter not in range(1, 21):
            raise ValueError(f"Unexpected method or chapter: {method}, {chapter}")
        if chapter in results[method]:
            raise ValueError(f"Duplicate script score: {method}, chapter {chapter}")
        scores = {metric: int(row[metric]) for metric in SCRIPT_METRICS}
        if any(score not in range(1, 6) for score in scores.values()):
            raise ValueError(f"Script scores must be integers from 1 to 5: {method}, chapter {chapter}")
        results[method][chapter] = scores

    output = []
    for method in SCRIPT_METHODS:
        missing = sorted(set(range(1, 21)) - results[method].keys())
        if missing:
            raise ValueError(f"{method} is missing chapters {missing}")
        chapters = results[method].values()
        averages = {metric: format(Decimal(sum(row[metric] for row in chapters)) / 20, ".2f")
                    for metric in SCRIPT_METRICS}
        output.append({"method": method, "chapters": len(chapters), **averages})
    return output


def listener_counts(rows):
    judgments = {}
    for row in rows:
        edition = row["edition"]
        chapter = int(row["chapter"])
        participant = row["listener"]
        metric = row["metric"]
        preference = row["preference"]
        if edition not in AUDIENCE_COUNTS or chapter < 1 or metric not in LISTENER_METRICS:
            raise ValueError(f"Unexpected listener edition, chapter or metric: {edition}, {chapter}, {metric}")
        if preference not in PREFERENCES:
            raise ValueError(f"Invalid preference: {preference}")
        key = (edition, participant, chapter, metric)
        if key in judgments:
            raise ValueError(f"Duplicate listener judgment: {key}")
        judgments[key] = preference

    output = []
    for edition, expected_listeners in AUDIENCE_COUNTS.items():
        group = {key[1:]: value for key, value in judgments.items() if key[0] == edition}
        participants = {key[0] for key in group}
        chapters = {key[1] for key in group}
        if len(participants) != expected_listeners or len(chapters) != 10:
            raise ValueError(f"{edition} requires {expected_listeners} listeners and 10 shared chapters")
        for metric in LISTENER_METRICS:
            counts = Counter(group.get((p, c, metric)) for p in participants for c in chapters)
            if None in counts:
                raise ValueError(f"{edition} has missing judgments for {metric}")
            output.append({
                "edition": edition, "metric": metric,
                **{choice: counts[choice] for choice in PREFERENCES},
                "total": counts.total(),
            })
    return output


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("table", choices=("scripts", "listeners"))
    parser.add_argument("csv", type=Path)
    args = parser.parse_args()
    try:
        if args.table == "scripts":
            rows = read_rows(args.csv, ("method", "chapter", *SCRIPT_METRICS))
            result = script_scores(rows)
        else:
            rows = read_rows(args.csv, ("edition", "listener", "chapter", "metric", "preference"))
            result = listener_counts(rows)
    except (OSError, ValueError) as exc:
        parser.exit(1, f"NovelCast evaluation: {exc}\n")
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
