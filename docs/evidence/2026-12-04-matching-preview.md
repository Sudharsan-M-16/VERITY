# Labeled synthetic candidate preview

The offline version-1 preview searches at most 4,095 nonempty subsets of a maximum of 12 eligible candidates. It requires an explicit group, the same tenant and currency, a bounded time window and integral minor units. It recommends references only after finding exactly one qualifying subset. It can examine a settlement against multiple payment candidates, or a payment against multiple settlement candidates by swapping sides. It has no ledger or allocation write path.

The test labels were written before running the matcher. Across ten distinct cases it found three of three expected unique suggestions with zero false suggestions. Seven of ten cases had no suggestion, including duplicate references, ambiguity, a candidate cap, late data, unrelated groups, foreign tenants, and unsupported currency. On this fixture set, precision was 3/3, recall was 3/3, suggestion coverage was 3/10 and abstention was 7/10. Each fixture was checked across 64 candidate orderings. These results are limited to the fixture family.

```powershell
python -m unittest verify.test_match_preview -v
```

The next production design needs an immutable review protocol, allocation ownership and conflict constraints covering two proposals whose candidate sets overlap. The existing production policy remains the source of financial decisions.
