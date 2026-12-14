# Key numbers

## Parking lot (throughput, packets/cycle)

| scenario | policy | A | B | C |
|---|---|---|---|---|
| equal | rr | 0.250 | 0.250 | 0.500 |
| equal | oldest | 0.526 | 0.263 | 0.210 |
| equal | WVC (tenant clock) | 0.333 | 0.333 | 0.333 |
| equal | WVC (slice clock) | 0.333 | 0.333 | 0.333 |
| B_weight4 | rr | 0.250 | 0.250 | 0.500 |
| B_weight4 | oldest | 0.526 | 0.263 | 0.210 |
| B_weight4 | WVC (tenant clock) | 0.250 | 0.500 | 0.250 |
| B_weight4 | WVC (slice clock) | 0.333 | 0.333 | 0.333 |

## 8×8 sweep (mean over 5 seeds; spread = per-slice throughput min/max across tenants)

| offered | policy | min/max | Jain | max dev from mean | throughput/slice | avg lat | worst p99 |
|---|---|---|---|---|---|---|---|
| 0.3 | Round-robin | 0.986 | 1.0000 | 0.9% | 0.300 | 9.4 | 40 |
| 0.3 | Oldest-first | 0.986 | 1.0000 | 0.8% | 0.300 | 9.3 | 21 |
| 0.3 | WVC | 0.987 | 1.0000 | 0.8% | 0.300 | 9.6 | 31 |
| 0.3 | Round-robin, contiguous | 0.986 | 1.0000 | 0.8% | 0.300 | 5.1 | 16 |
| 0.3 | WVC, contiguous | 0.986 | 1.0000 | 0.8% | 0.300 | 5.1 | 13 |
| 0.4 | Round-robin | 0.905 | 0.9984 | 5.7% | 0.343 | 25.2 | 119 |
| 0.4 | Oldest-first | 0.894 | 0.9981 | 6.4% | 0.362 | 22.5 | 48 |
| 0.4 | WVC | 0.999 | 1.0000 | 0.0% | 0.360 | 22.7 | 48 |
| 0.4 | Round-robin, contiguous | 0.982 | 0.9999 | 1.1% | 0.396 | 10.3 | 50 |
| 0.4 | WVC, contiguous | 0.991 | 1.0000 | 0.5% | 0.400 | 7.3 | 21 |
| 0.6 | Round-robin | 0.816 | 0.9930 | 12.0% | 0.344 | 29.1 | 120 |
| 0.6 | Oldest-first | 0.813 | 0.9931 | 12.0% | 0.358 | 25.5 | 53 |
| 0.6 | WVC | 0.999 | 1.0000 | 0.0% | 0.359 | 25.6 | 53 |
| 0.6 | Round-robin, contiguous | 0.633 | 0.9705 | 30.2% | 0.489 | 13.4 | 73 |
| 0.6 | WVC, contiguous | 0.710 | 0.9821 | 23.4% | 0.512 | 11.5 | 29 |
| 1.0 | Round-robin | 0.809 | 0.9925 | 12.8% | 0.343 | 29.2 | 121 |
| 1.0 | Oldest-first | 0.808 | 0.9924 | 12.5% | 0.358 | 25.7 | 53 |
| 1.0 | WVC | 1.000 | 1.0000 | 0.0% | 0.359 | 25.7 | 54 |
| 1.0 | Round-robin, contiguous | 0.546 | 0.9591 | 34.7% | 0.514 | 17.1 | 75 |
| 1.0 | WVC, contiguous | 0.625 | 0.9722 | 29.0% | 0.542 | 14.5 | 30 |

## Aggressor (accepted per slice / avg total latency, mean of 5 seeds)

| aggressor | policy | A | B | C | D |
|---|---|---|---|---|---|
| A | rr | 0.632 / 2014 | 0.200 / 7 | 0.199 / 8 | 0.200 / 9 |
| A | oldest | 0.674 / 1841 | 0.200 / 8 | 0.199 / 9 | 0.200 / 9 |
| A | wvc | 0.592 / 2368 | 0.200 / 7 | 0.199 / 8 | 0.200 / 8 |
| D | rr | 0.193 / 159 | 0.196 / 99 | 0.192 / 157 | 0.413 / 3091 |
| D | oldest | 0.199 / 18 | 0.200 / 15 | 0.199 / 17 | 0.460 / 3036 |
| D | wvc | 0.199 / 10 | 0.200 / 10 | 0.199 / 10 | 0.446 / 3130 |

## WVC period sweep (offered 0.6; min/max, total throughput/slice)

| clock | C | min/max | throughput/slice |
|---|---|---|---|
| wvc tenant | 1 | 0.808 | 0.359 |
| wvc tenant | 2 | 0.805 | 0.359 |
| wvc tenant | 4 | 0.999 | 0.360 |
| wvc tenant | 8 | 0.999 | 0.359 |
| wvc tenant | 16 | 0.999 | 0.359 |
| wvc tenant | 64 | 0.999 | 0.359 |
| wvc slice | 1 | 0.813 | 0.358 |
| wvc slice | 2 | 0.860 | 0.360 |
| wvc slice | 4 | 0.996 | 0.355 |
| wvc slice | 8 | 0.996 | 0.354 |
| wvc slice | 16 | 0.996 | 0.354 |
| wvc slice | 64 | 0.996 | 0.354 |
| RR (reference) | - | 0.816 | 0.344 |

## Mesh-size scaling (offered 1.0, saturated; mean of 5 allocations)

| mesh | policy | min/max | Jain | max dev | throughput/slice | worst p99 |
|---|---|---|---|---|---|---|
| 4×4 | Round-robin | 0.570 | 0.9466 | 40.2% | 0.648 | 45 |
| 4×4 | Oldest-first | 0.591 | 0.9519 | 37.8% | 0.655 | 25 |
| 4×4 | WVC | 0.630 | 0.9529 | 38.5% | 0.653 | 28 |
| 6×6 | Round-robin | 0.726 | 0.9859 | 19.1% | 0.441 | 85 |
| 6×6 | Oldest-first | 0.750 | 0.9862 | 18.0% | 0.462 | 38 |
| 6×6 | WVC | 0.968 | 0.9988 | 2.7% | 0.457 | 40 |
| 8×8 | Round-robin | 0.809 | 0.9925 | 12.8% | 0.343 | 121 |
| 8×8 | Oldest-first | 0.808 | 0.9924 | 12.5% | 0.358 | 53 |
| 8×8 | WVC | 1.000 | 1.0000 | 0.0% | 0.359 | 54 |
| 10×10 | Round-robin | 0.837 | 0.9930 | 11.5% | 0.277 | 180 |
| 10×10 | Oldest-first | 0.843 | 0.9951 | 10.4% | 0.300 | 61 |
| 10×10 | WVC | 0.999 | 1.0000 | 0.0% | 0.300 | 62 |
| 12×12 | Round-robin | 0.711 | 0.9836 | 18.6% | 0.235 | 319 |
| 12×12 | Oldest-first | 0.839 | 0.9942 | 11.5% | 0.255 | 82 |
| 12×12 | WVC | 0.999 | 1.0000 | 0.0% | 0.255 | 83 |
| 16×16 | Round-robin | 0.734 | 0.9854 | 18.5% | 0.171 | 750 |
| 16×16 | Oldest-first | 0.890 | 0.9975 | 7.0% | 0.195 | 100 |
| 16×16 | WVC | 1.000 | 1.0000 | 0.0% | 0.195 | 102 |

