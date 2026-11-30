# Contributing

Before proposing a change, read [the formulation](docs/FORMULATION.md) and [correction log](docs/CORRECTIONS.md). Do not modify historical materials in `docs/original`; their checksums preserve provenance. Add new scenarios under `examples/` and explain whether they are known feasible, provably impossible, or unclassified.

Use Python 3.10+ and run:

```bash
python -m unittest discover -s tests -v
python -m delivery_optimizer examples/demo.txt --algorithm both --seed 42
```

For solver changes, verify physical vehicle identities, capacity, unique assignments, missing IDs, return-to-depot distance and soft-priority behavior independently. Report seeds/settings and distinguish incomplete schedules from full-delivery solutions. Do not claim global optimality without a proof or exact reference result. Keep the runtime dependency-free unless there is a concrete, documented reason to change that.

The repository currently grants no open-source reuse license; contributions or reuse should be agreed with the authors.
