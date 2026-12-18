"""Compare every grammar seed with live observations, including failed pairs."""
import argparse
from collections import Counter
from hashlib import sha256
import json
from pathlib import Path

from verify.compare_generated import verify_trial
from verify.compare_lifecycle import equal, unique_pairs
from verify.lifecycle_grammar import describe, reconstruct, render, trials

ZERO = ("unbalanced_journals", "events_without_work", "duplicate_economic_effects",
        "cross_payout_reuse", "allocation_projection_disagreements", "posted_without_economic_fact",
        "payment_case_evidence_disagreements")


def expected_counts(pair):
    # Invalid lifecycles and missing parents deliberately leave work outside DONE.
    final = Counter()
    for trial in pair:
        book, _, _ = list(reconstruct(trial))[-1]
        final.update(status for status, _ in book.states.values())
    return dict.fromkeys(ZERO, 0) | {"work_not_done": final["WAITING"] + final["QUARANTINED"]}


def compare(inputs, path):
    errors, results = [], []
    lines = path.read_bytes().splitlines()
    equal("pair count", len(inputs) // 2, len(lines))
    for index, line in enumerate(lines):
        pair = inputs[2 * index:2 * index + 2]
        actual = json.loads(line, object_pairs_hook=unique_pairs)
        equal("pair width", 2, len(actual))
        seen = set()
        for trial, row in zip(pair, actual):
            seed = trial["seed"]
            try:
                current = verify_trial(trial, row)
                if seen & current:
                    raise ValueError("Receipt reused across the tenant pair")
                seen.update(current)
            except (AssertionError, KeyError, TypeError, ValueError) as error:
                errors.append(dict(seed=seed, reason=str(error)))
            results.append(dict(seed=seed, stages=len(trial["stages"]),
                                input_sha256=sha256(render([trial])).hexdigest()))
        try:
            equal("SQL invariants", expected_counts(pair), actual[1]["pairInvariants"])
        except (KeyError, ValueError) as error:
            errors.append(dict(pair=[t["seed"] for t in pair], reason=str(error)))
    return dict(inputs=describe(inputs), per_seed=results, pairs=len(lines),
                observations_sha256=sha256(path.read_bytes()).hexdigest(), failures=errors)


def verify(folder, seed=None):
    inputs = trials(seed)
    if (folder / "inputs.json").read_bytes() != render(inputs):
        raise ValueError("Generator inputs changed before comparison")
    result = compare(inputs, folder / "observations.ndjson")
    (folder / "summary.json").write_bytes(render(result))
    if result["failures"]:
        raise ValueError(f"{len(result['failures'])} differences, see {folder}/summary.json. "
                         f"First difference {str(result['failures'][0])[:300]}")
    counts = result["inputs"]
    print(f"Grammar verified {counts['histories']} histories, {counts['stages']} PostgreSQL boundaries "
          f"and fixed-cutoff reports, {result['pairs']} pairs with eight SQL invariants each")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("folder", type=Path)
    parser.add_argument("--seed", type=int)
    args = parser.parse_args()
    verify(args.folder, args.seed)
