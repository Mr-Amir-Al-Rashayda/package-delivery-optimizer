# Runnable scenarios

`demo.txt` reproduces the supplied configuration. `extra-01` through `extra-08` extract all eight configuration blocks from the extra-cases document, in source order. The raw document is retained under `docs/original`; headings/prose are removed only from runnable copies. No package data or capacities have been changed.

| File | Source scenario | Packages | Demand kg | Capacity kg | Known feasibility facts |
| --- | --- | ---: | ---: | ---: | --- |
| demo.txt | Original default | 10 | 106.4 | 290 | No immediate capacity obstruction |
| extra-01.txt | Case 1, “Basic Feasibility” | 10 | 330 | 200 | Impossible full delivery: total demand too large |
| extra-02.txt | Case 2, Priority Handling | 10 | 190 | 100 | Impossible full delivery: total demand too large |
| extra-03.txt | Case 3, Distance Optimization | 10 | 100 | 200 | All packages fit a single vehicle by weight |
| extra-04.txt | Case 4, Overcapacity | 10 | 330 | 200 | ID 10 weighs 150 kg; no vehicle can carry it |
| extra-05.txt | Case 5, SA/GA comparison | 10 | 300 | 300 | Tight packing; no capacity slack |
| extra-06.txt | Case 6, Scalability | 10 | 300 | 1000 | Source contains 10 packages, unlike the DOCX's 100-package description |
| extra-07.txt | Unnumbered block after case 6 | 30 | 1655 | 500 | Impossible full delivery; source declares a 200×200 grid |
| extra-08.txt | Case 7, Complex | 20 | 1650 | 325 | Impossible full delivery; IDs 13–20 exceed the largest 90 kg vehicle |

An absence of a simple obstruction is not a proof of feasibility. A complete checked route assignment is a constructive feasibility witness; an incomplete heuristic result without a diagnostic is not an infeasibility proof.

```bash
python -m delivery_optimizer examples/extra-04.txt --algorithm both
```

This intentionally returns **exit code 2** and writes partial route results. It must not be treated as a successful full-delivery example.

The unit tests add a separately seeded **100-package** scenario, plus the four-package basic-capacity and three-package priority-deferral examples described in the DOCX. Missing coordinates are explicitly synthetic in those tests. No unsupported claim of a five-minute scalability guarantee or exact optimal-distance threshold is made.
