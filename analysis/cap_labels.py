"""Count gradeable labels produced at the token ceiling in the two verified studies."""
import argparse
import json
from pathlib import Path


def count(study, expected):
    seen = valid = correct = 0
    for path in (study / "outputs").rglob("predictions.jsonl"):
        with path.open() as stream:
            for line in stream:
                row = json.loads(line)
                seen += 1
                if row["limit"] and row["status"] == "valid":
                    valid += 1
                    correct += row["prediction"] == row["gold"]
    if seen != expected:
        raise ValueError(f"Expected {expected:,} verified predictions in {study}, found {seen:,}")
    return valid, correct


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("main_study", type=Path)
    parser.add_argument("wording", type=Path)
    args = parser.parse_args()
    original = count(args.main_study, 329088)
    fresh = count(args.wording, 13824)
    print("study,valid_at_ceiling,correct_at_ceiling")
    print(f"original,{original[0]},{original[1]}")
    print(f"wording,{fresh[0]},{fresh[1]}")
    print(f"combined,{original[0] + fresh[0]},{original[1] + fresh[1]}")


if __name__ == "__main__":
    main()
