"""Check the proposed review vectors against PostgreSQL NUMERIC, with no application connection."""
import secrets
import subprocess
from fractions import Fraction
from pathlib import Path

from verify.fx_fixture import CATALOG, Exchange, calculate


SQL = """
WITH quotes(id, numerator, denominator) AS (
  -- Target minor units per source minor unit, independently scaled by hand.
  VALUES ('Q1',83334::numeric,1000), ('Q2',165,2), ('Q3',555,10)
), samples(amount) AS (
  SELECT generate_series(1,1000)::numeric
  UNION ALL SELECT 9223372036854775807::numeric
), parts AS (
  SELECT id, amount, denominator, div(amount*numerator,denominator) AS whole,
         mod(amount*numerator,denominator) AS remainder
  FROM quotes CROSS JOIN samples
), rounded AS (
  SELECT *, CASE WHEN 2*remainder > denominator OR
      (2*remainder = denominator AND mod(whole,2) = 1) THEN 1 ELSE 0 END AS carry
  FROM parts
)
SELECT id,amount,whole+carry,remainder-carry*denominator,denominator FROM rounded ORDER BY id,amount;
"""


def main():
    image = next(line.split("image: ")[1] for line in Path("compose.yml").read_text().splitlines()
                 if "image: postgres:" in line)
    name = "verity-fx-review-" + secrets.token_hex(6)
    command = ["docker", "run", "--name", name, "--rm", "--pull=never", "--network=none",
               "--tmpfs", "/var/lib/postgresql:size=256m", "-i", "--user=postgres",
               "--entrypoint=sh", image, "-ec", """
        export PGDATA=/var/lib/postgresql/fixture
        initdb -A peer --auth-host=reject -D "$PGDATA" >/dev/null
        pg_ctl -s -w -l /tmp/postgres.log -o "-c listen_addresses='' -c default_transaction_read_only=on" start
        trap 'pg_ctl -s -w -m fast stop' EXIT
        psql -XAtq -v ON_ERROR_STOP=1 -d postgres
    """]
    rows = subprocess.check_output(command, text=True, input=SQL, timeout=90).splitlines()
    expected = {(key, n) for key in CATALOG for n in [*range(1, 1001), 2**63 - 1]}
    overflow = 0
    for row in rows:
        key, raw, target, residual, denom = row.split("|")
        amount = int(raw)
        expected.remove((key, amount))
        quote = CATALOG[key]
        event = Exchange("fixture", "fx-review-v1", key, quote, quote.start, amount)
        try:
            outcome = calculate(event)
        except ValueError as exc:
            if int(target) < 2**63 or str(exc) != "unsupported target amount":
                raise
            overflow += 1
            continue
        if (int(target) >= 2**63 or outcome.lines[2][2] != int(target)
                or outcome.residual != Fraction(int(residual), int(denom))):
            raise ValueError(f"mismatch for {key} at {amount}")
    if expected or overflow != 3:
        raise ValueError("incomplete vector coverage")
    print(name, "PASS", len(rows)-overflow, "exact comparisons,", overflow, "overflow rejections")


if __name__ == "__main__":
    main()
