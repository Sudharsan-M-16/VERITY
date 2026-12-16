"""Compare seeded PostgreSQL observations to the source-only financial oracle."""
import argparse
from pathlib import Path

from verify.compare_lifecycle import compare, equal, read
from verify.generated_lifecycle import INPUT, render


def verify(path):
    if INPUT.read_bytes() != render().encode():
        raise ValueError("Generated source histories do not match their seeds")
    inputs, observed = read(INPUT), read(path)
    equal("trial count",len(inputs),len(observed))
    for trial, actual in zip(inputs, observed):
        equal("seed",trial["seed"],actual["seed"])
        equal("tenant",trial["tenant"],actual["tenant"])
        compare(trial["stages"],actual["snapshots"])
    print(f"{len(inputs)} generated histories across two tenants, {sum(len(t['stages']) for t in inputs)} boundaries agree")


if __name__ == "__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("observations",type=Path)
    verify(parser.parse_args().observations)
