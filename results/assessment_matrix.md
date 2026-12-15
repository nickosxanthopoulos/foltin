# Scenario assessment matrix (framework KPI 1-8)

Generated 2026-12-15 22:36 by kpis.py from `Monte Carlo batch of 29 Nov 2026 (6 scenarios x 30 runs, made before the Dec changes: no queue data, trucks' CO2 computed as petrol cars; M1/M2 need the new batch)`. Unit values: `costs_greece.json` (SHA-1 de859c118c69), EUR at 2016 prices.

**Data source:** SUMO simulation (no field / real-time observations). **Valuation:** EUR, 2016 prices. **Population:** all trips of cars, trucks and buses that wanted to depart in the scenario hour (3600-7200 s, scheduled departure = depart - departDelay); the ambulance is reported separately. **Horizon:** each of these trips from its scheduled departure until it arrives (the simulation runs until the network is empty, at most 10800 s), so delay that spills over after the scenario hour is counted.

Cells: mean over the Monte Carlo runs [95 % confidence interval]. Money: central unit values [95 % CI]; *range* = mean with the low and with the high unit values. Every comparison is run i of the scenario against run i of its reference (same seed, same vehicles).


## Peak demand (91 %) - reference S0 = S0B

Runs per scenario: S0B 30, S0B_CRASH 30, S0B_WORKS 30.

| Measure | S0 baseline<br>`S0B` | S1 crash<br>`S0B_CRASH` | S2 roadworks<br>`S0B_WORKS` |
|---|---|---|---|
| Vehicle delay D (total, vs free flow) [veh·h] | 56.6 [54.6, 58.6] | 79.3 [54.8, 103.8] | 141.3 [129.8, 152.9] |
| KPI 1 · Additional vehicle delay ΔD (all) [veh·h] | reference | 23.8 [−1.3, 48.8] | 84.9 [74.3, 95.6] |
| ↳ passenger cars ΔD_P [veh·h] | reference | 22.6 [−1.3, 46.4] | 80.9 [70.5, 91.4] |
| ↳ freight trucks ΔD_F [veh·h] | reference | 1.02 [0.05, 1.99] | 3.09 [2.92, 3.27] |
| Mean travel time [min] | 2.93 [2.87, 2.98] | 3.58 [2.91, 4.24] | 5.24 [4.94, 5.54] |
| KPI 2 · Relative travel-time increase ΔT [%] | reference | 23.0 [−1.5, 47.4] | 79.0 [69.7, 88.3] |
| KPI 3 · Queue length P95 (main corridor incl. spill-back) [m] | — | — | — |
| ↳ queue length, mean [m] | — | — | — |
| KPI 4 · Passenger delay cost C_P [EUR] | reference | 183 [−10, 376]<br>*range 111 … 264* | 655 [570, 739]<br>*range 398 … 947* |
| KPI 5 · Freight delay cost C_F [EUR] | reference | 12 [1, 23]<br>*range 7 … 24* | 36 [34, 38]<br>*range 21 … 72* |
| KPI 6 · Additional CO₂ cost C_CO2 [EUR] | reference | 10 [4, 15]<br>*range 5 … 13* | 42 [39, 44]<br>*range 23 … 57* |
| Selected total cost C_P + C_F + C_CO2 [EUR] | reference | 204 [−5, 413]<br>*range 123 … 301* | 732 [646, 818]<br>*range 442 … 1,076* |
| KPI 7 · Socio-economic impact reduction R [%] | n/a | n/a | n/a |
| KPI 8 · Residual socio-economic impact C_M [EUR] | n/a | n/a | n/a |
| ↳ avoided cost C_D − C_M [EUR] | n/a | n/a | n/a |
| Bus passenger delay cost (supplementary, not in total) [EUR] | reference | 22 [−8, 53]<br>*range 14 … 30* | 121 [95, 148]<br>*range 74 … 162* |
| Ambulance response time (supplementary) [s] | 121 [110, 131] | 202 [120, 284] | 222 [200, 243] |

## Normal demand (70 %) - reference S0 = S0A

Runs per scenario: S0A 30, S0A_CRASH 30, S0A_WORKS 30, S0B 30.

| Measure | S0 baseline<br>`S0A` | S1 crash<br>`S0A_CRASH` | S2 roadworks<br>`S0A_WORKS` | S3 demand +30 %<br>`S0B` |
|---|---|---|---|---|
| Vehicle delay D (total, vs free flow) [veh·h] | 33.6 [33.0, 34.1] | 36.1 [34.1, 38.1] | 45.7 [44.1, 47.3] | 56.6 [54.6, 58.6] |
| KPI 1 · Additional vehicle delay ΔD (all) [veh·h] | reference | 3.3 [1.4, 5.2] | 12.6 [11.3, 13.9] | 23.0 [21.4, 24.7] |
| ↳ passenger cars ΔD_P [veh·h] | reference | 3.1 [1.3, 4.9] | 11.6 [10.4, 12.8] | 21.9 [20.3, 23.4] |
| ↳ freight trucks ΔD_F [veh·h] | reference | 0.17 [0.02, 0.31] | 0.89 [0.79, 0.99] | 0.96 [0.77, 1.15] |
| Mean travel time [min] | 2.54 [2.52, 2.56] | 2.66 [2.58, 2.73] | 2.99 [2.94, 3.04] | 2.93 [2.87, 2.98] |
| KPI 2 · Relative travel-time increase ΔT [%] | reference | 4.5 [2.0, 7.1] | 17.6 [15.9, 19.2] | 15.3 [13.4, 17.1] |
| KPI 3 · Queue length P95 (main corridor incl. spill-back) [m] | — | — | — | — |
| ↳ queue length, mean [m] | — | — | — | — |
| KPI 4 · Passenger delay cost C_P [EUR] | reference | 25 [11, 39]<br>*range 15 … 36* | 94 [84, 104]<br>*range 57 … 136* | 177 [164, 190]<br>*range 108 … 256* |
| KPI 5 · Freight delay cost C_F [EUR] | reference | 2 [0, 4]<br>*range 1 … 4* | 10 [9, 11]<br>*range 6 … 21* | 11 [9, 13]<br>*range 6 … 22* |
| KPI 6 · Additional CO₂ cost C_CO2 [EUR] | reference | 3 [1, 5]<br>*range 2 … 5* | 12 [10, 13]<br>*range 6 … 16* | 13 [11, 15]<br>*range 7 … 17* |
| Selected total cost C_P + C_F + C_CO2 [EUR] | reference | 30 [12, 48]<br>*range 18 … 45* | 116 [104, 128]<br>*range 69 … 173* | 201 [185, 217]<br>*range 121 … 296* |
| KPI 7 · Socio-economic impact reduction R [%] | n/a | n/a | n/a | n/a |
| KPI 8 · Residual socio-economic impact C_M [EUR] | n/a | n/a | n/a | n/a |
| ↳ avoided cost C_D − C_M [EUR] | n/a | n/a | n/a | n/a |
| Bus passenger delay cost (supplementary, not in total) [EUR] | reference | 4 [2, 7]<br>*range 3 … 6* | 14 [10, 18]<br>*range 9 … 19* | 27 [17, 36]<br>*range 16 … 36* |
| Ambulance response time (supplementary) [s] | 99 [91, 107] | 130 [89, 172] | 152 [138, 167] | 121 [110, 131] |

### Notes

- **Matched trips**: run *i* of a scenario and run *i* of its reference have the same vehicles (same seed, same scheduled departures), so ΔD = Σ(t_i,s − t_i,0) is computed vehicle by vehicle; t_i includes the wait to enter the network.
- **S3 (demand +30 %)** compares S0B with S0A: they have different vehicles, so it cannot be matched. ΔD there is the change in total delay (timeLoss + departDelay) and the CO₂ change is the change in CO₂ per trip × trips of S0B (the extra trips' own emissions are not a congestion cost).
- **KPI 3** is the 95th percentile over time (10 s samples, scenario hour) of the stopped vehicles on the main corridor plus the main-road vehicles that cannot enter the network yet, in metres (vehicle length + 2.5 m); empty when the runs were made before the queue measurement existed.
- **KPI 7** is the ratio of the means over the runs, (ΣC_D − ΣC_M)/ΣC_D, with a bootstrap 95 % interval; it is not reported when C_D ≤ 0.
- **Selected total** = passenger delay + freight delay + CO₂ only (no fuel, vehicle operating or other emissions costs, so nothing is counted twice). It is a selected socio-economic impact, not the total damage to society. Bus passengers are shown separately (occupancy not sourced).
- Unit values and their sources: `costs_greece.json`.
