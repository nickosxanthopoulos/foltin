 # 
# foltin
cd "Ilioupoli simulation"

Traffic Congestion Simulation

#Work Packages for Traffic Simulation 2026-2027

## WP1 protocol

## WP2 protocol -Mathematical Programming Module

**Add the cascade** impact of these disruptions in real time. 
Try to find a dataset that is connected to a crossroad, so we can have starting variables. After that we could maybe have the disruption scenarios done with Monte-Carlo Simulation . 
Find some disruptive scenarios examples


The academic paper validates that traffic is random and SUMO experiments are very insufficient,  so they use Monte-Carlo simulations to make 100 different scenarios. 
SUMO will be used anyways.

Generative AI can help define the 5 temperaments of drivers, speedFactor, accel ?  ? , 
**LOOK INTO QGIS**
## WP3 protocol - SUMO Baseline
Probabilistic Spawning: Instead of spawning vehicles at fixed, robotic intervals, the paper strongly recommends using probabilistic (randomized) departure processes to accurately create real-world traffic jams and platoons.

Strategic Sensor Placement: To feed accurate data into your Python scripts, the authors recommend using specific lane area detectors (E2) positioned carefully at intersections to measure physical queue lengths - this might not happen but its possible

<img width="826" height="342" alt="image" src="https://github.com/user-attachments/assets/f750b76e-6a19-4cab-b501-98c903f74559" />


<img width="884" height="678" alt="image" src="https://github.com/user-attachments/assets/583e47d3-0db3-47d1-91d5-cd586f02a6d3" />

SUMO function : vClass="emergency" for emergency vehicles like ambulances, high class people

It is highly recommended to:
The authors warn that automatically imported OpenStreetMap geometries often contain inconsistencies and unrealistic junction configurations. They recommend manually constructing the infrastructure using SUMO's -netedit- tool with satellite imagery as a background.

------ For our project we can use : https://dopravniinfo.gov.cz/en/, which is provided by mr. foltin, which provides updated timelines every 2 mins

=> CAREFUL!:!:!- For highway merges, they recommend using "unregulated" junctions so that simulated drivers merge assertively; otherwise, if configured as regulated, digital drivers will wait excessively for large gaps and artificially skew your congestion data. For merges you can use the "zipper" method, which is highly productive and loses less time in traffic.

To generate realistic traffic jams, the paper advises creating at least five distinct driver behavior groups with varying levels of aggressiveness (adjusting acceleration, deceleration, and lane-changing behavior) rather than using a single homogeneous driver profile.

                                                      -The previous might be done with monte carlo simulation-



FOR SUMO TO WORK WE NEED 3 DIFFERENT XML FILES:


1. The Network File (.net.xml) : physical geometry of intersection, can be drawn in -netedit-(graphical interface) and doesn't need to be written in code
.net.xml (The Map): Built visually in netedit, or generated automatically from OpenStreetMap data using a SUMO command-line tool called netconvert.

3. The Demand File (.rou.xml) : this will be definitely be written in code(who is driving and direction, routes, spawn rate of vehicles)
<img width="713" height="179" alt="image" src="https://github.com/user-attachments/assets/e5c2242b-934f-463e-b899-76e665e48345" />

4. The Configuration File (.sumocfg) : this is the master file, it will be able to take both of the above files(.net.xml , .rou.xml) aswell as other parameters like start/end times.

The driver's temperament(passive-aggressive) will be modified through a different Monte-Carlo Simulation with lets say 5 different scenarios. This will be shown in the .rou.xml file by changing the random seed. Some parameters that can be stored in this file can be the time the passenger leaves for work, and how they change lanes.

-IMPORTANT- This random driver shuffling happens in every single scenario you test (Baseline, Disrupted, and Mitigated). It proves to your professor that your results are not just a lucky coincidence based on one specific arrangement of cars.

<img width="691" height="536" alt="image" src="https://github.com/user-attachments/assets/64cdc835-4f23-473f-a68f-382de0830157" />

<img width="796" height="283" alt="image" src="https://github.com/user-attachments/assets/904c3715-89ad-47c2-94aa-8daeba269edd" />

NOW FOR THE DISRUPTIONS
-Physical Disruptions (Crash/Closure): You physically block a lane in the SUMO network using TraCI or Netedit for a specific amount of time.

-Weather Disruptions (Rainfall): You use TraCI to globally reduce the speed limits, lower the friction/acceleration parameters, and force drivers to leave larger safety gaps due to wet roads.

This could be determined with Monte-Carlo Simulation(higher difficulty but much nicer) - it can determine the ANNUAL cost of traffic disruptions.
==> Lets call this monte carlo simulation MC-disruptions and the other one that tracks the drivers temperament as MC-temperament.

**MICROSCOPIC ANALYSIS - Cordoning - Sub-networking :**  Υπολογίζει με ακρίβεια χιλιοστού και δευτερολέπτου τη συμπεριφορά κάθε οχήματος (επιτάχυνση, απόσταση ασφαλείας μέσω car-following μοντέλων, αλλαγή λωρίδας). Είναι εξαιρετικά λεπτομερές αλλά βαρύ υπολογιστικά.
 
<img width="759" height="149" alt="image" src="https://github.com/user-attachments/assets/d599f57a-0c7d-4ddc-8b07-c72dd6a25c52" />


**MESOSCOPIC ANALYSIS :**

<img width="797" height="414" alt="image" src="https://github.com/user-attachments/assets/576501b8-f745-44be-8b1a-252964db708c" />

CORDONING happens only when we need to solve the problem into sub-problems, so that it is not heavy programmatistika.


<img width="789" height="463" alt="image" src="https://github.com/user-attachments/assets/123a9151-956e-4440-bf0b-9c08916293e7" />

**PARATIRISEIS APO DIAFORA PEIRAMATA STO SUMO(BOLOGNA)** 
We can see that the simulation is running just right, infact for 1 real time hour (8.00-9.00) of our dataset vscode is running the simulation for 3600sec(60minsx60secs) which is absolutely correct. 

<img width="683" height="348" alt="image" src="https://github.com/user-attachments/assets/722b2f48-8d2e-4fd2-8c7b-977599b1afd5" />

Now that this is fine, i tried to implement an E2 detector, so we can detect how much saturation* is at a certain road lane. After implenting it we saw some Plhrothta(saturation%). Using this block of code we successfully added more cars into the timesteps (1500-1899) until our new addition the **AMBULANCE** got added. 
<img width="448" height="599" alt="image" src="https://github.com/user-attachments/assets/1b7b1f47-a191-45ad-abd9-14027b7d4e2f" />


<flow id="traffic_jam" type="private" begin="1500" end="1899" number="60">
    <route edges="210 43[0] 43[1] 201 204a[0] 204b[0] 204[1][0] 204[1][1]"/>
</flow>

MY NEXT GOAL WILL BE TO MAKE THE TRAFFIC LIGHT FASTER AT THE EXACT LANE OF THE AMBULANCE SO THAT THE DELAY IS REDUCED FROM 4 sec ===> 3 sec ( 4 alerts means a duration of 4seconds for the ambulance to pass the route we set for it). TRY TO MAKE A "GREEN WAVE" so that e.g. the next 3 traffic lights phase's turns green and the ambulance can pass through without any problem. 

<img width="722" height="137" alt="image" src="https://github.com/user-attachments/assets/a6e5c64e-fe13-40f4-a523-2b8bb3c03843" />


**DYNAMIC APPROACH** 

<img width="849" height="333" alt="image" src="https://github.com/user-attachments/assets/5ebb0fb1-82b1-4529-b323-75e9ffe39acb" />


<img width="779" height="312" alt="image" src="https://github.com/user-attachments/assets/f7eaa1cf-4021-4421-8b8d-c8b9af0dda57" />

Me to OSMWEBWIZARD.PY pairnw mia sygkekrimenh perioxh pou thelw apo opoudipote kai auto amesws tha mpei sto sumo san net.xml 

Me to netedit tha svisw ta axrista mikra stena pou mas varenoun ypologistika

-Επίλεξε έναν δρόμο (edge) και πειραματίσου. Πρόσθεσε μια έξτρα λωρίδα, άλλαξε το όριο ταχύτητας, ή μετέτρεψε τη δεξιά λωρίδα σε αποκλειστική λωρίδα λεωφορείων.

Mporw na allaksw tis faseis tou kathe fanariou.
Me to randomTrips.py tha spawnarw random amaksia se random shmeia, mporw na valw asthenoforo. Για να το κάνεις πραγματικά δυναμικό, πρόσθεσε μια συνθήκη στο TraCI script (π.χ. traci.edge.setDisallowed). Pou tha svinei ena kentriko edge kai tha dw pws tha ginoun reroute ta amaksia etsi

Paratiroume oti xwris green wave to asthenoforo ekana 519 deutera enw me green wave  ekana 690 deutera. Auto paratiroume oti einai logw tou "cluster". Όταν ο κώδικάς μας ανάγκασε ακαριαία όλα τα φανάρια να γίνουν κόκκινα ('r'), "πάγωσε" αμέσως τα αυτοκίνητα που εκείνη τη στιγμή διέσχιζαν τη διασταύρωση. Αυτά τα εγκλωβισμένα οχήματα έμειναν ακίνητα στη μέση του κόμβου, κλείνοντας εντελώς τον δρόμο του ασθενοφόρου!

"Δοκιμάσαμε την ακαριαία επιβολή πράσινου στο ασθενοφόρο και κόκκινου στους υπόλοιπους. Τα αποτελέσματα έδειξαν αύξηση του χρόνου από 519s σε 690s. Αυτό αποδεικνύει πρακτικά ότι στους μεγάλους κόμβους (clusters), ένα δυναμικό σύστημα Green Wave απαιτεί φάση εκκένωσης (clearance time/πορτοκαλί) πριν δώσει πράσινο, ώστε να μην παγιδεύονται οχήματα μέσα στο 'κουτί' της διασταύρωσης."

##A/B testing: Senario A:
-No Green Wave, 65/35 split, no rerouting for the ambulance

Senario B:
-Green wave, Dynamic GPS for ambulance

GOal: compare both scenarios and make a conclusion for the time "won" . THis will then be used in the mitigation scenario

<img width="591" height="321" alt="image" src="https://github.com/user-attachments/assets/141c9c1c-b7ad-4ebe-9e7d-e72f288ae94f" />


**Monte Carlo Scripting: You will wrap your entire SUMO execution in an outer Python for loop (e.g., for i in range(100):). This loop will randomly generate the scale factor, accident location, and disruption duration for each run, saving the output to a CSV.**


<img width="750" height="400" alt="image" src="https://github.com/user-attachments/assets/adb37796-aff7-4688-9300-e8f0b2204fdf" />

Auto to kanoume gia na epilegetai gia to asthenoforo PANTA o taxyteros dromos vazontas amaksia "scouts" pou trexoun 100-200 step nwritera apo auto kai scoutaroun tous dromous. To ena scout paei ston kentriko dromo, to allo stous dipla dromous kai mas deixnei stin pragmatikothta poios dromos einai protimoteros!


Prepei oposdipote na ftiaksw ta 2 intersection sto netedit <img width="596" height="728" alt="image" src="https://github.com/user-attachments/assets/684a9cf9-65c1-48ad-a335-ed1fe4420d25" /><img width="411" height="433" alt="image" src="https://github.com/user-attachments/assets/87249f19-673e-441e-96b1-5f2c3e626ce5" />


**Eftiaksa ta interstection, tha prepei na dw pws ftiaxnw ton dromo pou xalasa**






## WP4 protocol - INFLUXDB & Grafana Dashboard
Graphs-Statistics of C02 Emissions and other measures.
Python starts solving and then takes the outputs that are visualized by InfluxDB and Grafana.
When SUMO and InfluxDB have to be connected Generative AI will take data from the E2 detector(think of it as a camera above the street on the SUMO simution that collects data) , extracts code from TraCl and pushes it to dashboard

Since you are already thinking in terms of multi-sensor data fusion, this would look fantastic on your Grafana dashboard for Work Package 4. You could have a live chart plotting "Sensor A Arrivals" vs. "Sensor B Departures," where a massive divergence between the two lines visually proves to your professor exactly when and where the accident happened.




Prepei na dw 


## WP5 protocol - Socioeconomic calculations & GIS Analysis

Ready-Made Mitigation Strategies (WP6)Applying stochastic signal optimization to reduce the socio-economic costs of your disrupted intersection.

**LOOK INTO QGIS**
## WP6 protocol - Mitigation Tables, Strategies - Traffic Light Altering


**Max-Pressure Control:

A decentralized, reactive system that changes traffic lights dynamically based on which lane has the highest "pressure" (longest queue of waiting vehicles). 

SCOOT/SCATS:A coordinated approach that adapts the overall traffic light cycle length and green splits based on how saturated the lanes are. 

When comparing two different traffic controllers, you must evaluate them using identical random seeds. This ensures that the exact same "random" traffic demand is applied to both scenarios, proving that any improvement is strictly due to your smart traffic lights, not just a lucky dice roll.



===Resilience Matrix (Next move after the traffic light altering or any other proposal):
Shows how much less your delays/costs/dissatisfaction has changed:
In transportation engineering, a resilience matrix is a structured table used to evaluate how well a traffic network absorbs a shock and recovers from it. It allows engineers and city planners to see the exact value of a mitigation strategy at a glance.

To build it, you compare your performance indicators (like delay, emissions, and socio-economic cost) across three distinct states:

Baseline State: The network running normally on a standard day.

Disrupted State: The network suffering an unmanaged shock (e.g., a lane closure or accident).

- WHY THIS DOESNT WORK -

The "Fake" Saturation Problem: When there is a vehicle that has stopped directly on top of the sensor, it is translated by the sensor as if there is congestion in the lane and so the traffic light turns green by demand. The algorithm will try to hold the light green forever, permanently starving all cross-traffic.
Because SCOOT/SCATS adapts green splits based on how saturated the lanes are, a parked car registers as 100% saturation. It will continuously allocate the maximum possible green time to that empty lane every single cycle, wasting precious time.

<ins> What needs to happen:

Program a Maximum Green Constraint (e.g., a hard cap of 60 seconds) into your SUMO traffic lights. No matter how high the pressure gets, the system must force a phase change when the timer hits zero. Real-world systems also use "Detector Fault Logic"—if a sensor reads 100% occupancy for several minutes without a single gap, the system flags the sensor as broken and ignores it. Could be used but not really optimal as it's more mpakaliko and not truly optimal. 

Introducing the Discharge Rate: ( Python has to look at both queue length from the sensor + the discharge rate - secondary sensor)
For a lane that is blocked, the discharge rate is exactly zero 0 . This means that no cars pass the intersection and so the lane doesn't "discharge" . 

Python turns the light green for the jammed lane

Python waits 5 seconds to let drivers react

Pyhton asks "How many cars have crossed the line in the last 5 seconds?"

Sensor sends a signal that says "0 cars passed on the lane"

Python realizes that the lane is blocked and or the queue sensor is broken.

Python immediately executes a "Phase Abort." It cuts the green light short, triggers the yellow light, and gives the green light to the cross-traffic so the intersection does not go to waste.

What happens if 2 cars pass the blocking vehicle by switching lanes and then switch back into the blocked lane- the sensor counts 2 cars that passed by. If the light is green and the downstream sensor detects less than 15% of the upstream sensor's volume, flag a lane blockage and abort the green phase. - This has to be integrated - 

**Sensor A**
(The Upstream Detector): Placed at the beginning of the road segment, this sensor acts as the "Input." It counts those 15 cars entering the lane.

**Sensor B**
(The Downstream/Stop-Line Detector): Placed at the traffic light, this sensor acts as the "Output." It measures the actual discharge rate.

**The "Delta"** (Anomaly Trigger): Your Python script simply subtracts the output from the input. If Sensor A counts 15 cars, but Sensor B only counts 0 to 2 cars passing during a green phase, the mathematical delta rapidly spikes. The algorithm instantly knows there is a physical blockage trapped between Sensor A and Sensor B.

**I WOULD NEED TO ADD THE CASCADE IMPACT OF THESE DISRUPTIONS**

What happens in other roads that are connected, the current crossroad we are taking the research at. What happens to close buildings (universities, hospitals etc)

**LOOK INTO QGIS**




**HOW TO MAKE SUMO WORK**

<img width="796" height="227" alt="image" src="https://github.com/user-attachments/assets/864ab694-3b27-47ac-bd37-e7cff7357e68" />
<img width="891" height="375" alt="image" src="https://github.com/user-attachments/assets/a45f610c-5d07-43db-8f55-68a76e5fb1d2" />



##conclusions 


Realismos SUMO (Microscopic Traffic): Eixame orisei sto XML thn anaxwrhsh tou asthenoforou sto step 1900, alla auto mpike pragmatika sthn prosomoiwsh sto step 1913. Auto apodeiknyei poso realistika douleuei to SUMO: To systhma den petakse to amaxi magika panw se alla, alla perimene 13 deuterolepta wste na dhmiourghthei to aparaithto asfales keno (car-following gap) sthn asfalto gia na mpei sthn kinhsh.   

Epityxhs Leitourgia Green Wave (V2I): Sto terminal katagrafhkan synexomenes energies paremvashs ([GREEN WAVE] Forced Prasino). Vlepoume oti o Python kwdikas energei thlepathtika se polles diaforetikes apostaseis (p.x. otan entopizei to fanari sta 149.5m, 143.6m, 128.5m, h akoma kai sta 112.1m). Auto shmainei oti to systhma proteraiothtas (Vehicle-to-Infrastructure) parakolouthei to asthenoforo real-time kai tou anoigei ton dromo xwris na to anagkasei na frenaerei sto kokkino.  

Apolyth Statherothta twn Xronwn: To asthenoforo eftase ston proorismo tou sto step 2253, dinontas mas enan epishmo teliko xrono diadromhs 340 deuteroleptwn. To dynamiko GPS tou (<trip> rerouting) ton apemakryne apo ton kykloforiako forto twn 1000 oxhmatwn.   

Ygeia tou Diktyou (No Gridlocks): Paroti o algorithmos evaze mpros to Green Wave kai forsarize prasina fanaria, vlepoume apo ta stats sou oti to ypoloipo diktyo ths Hlioupolhs synexise na leitourgei fysiologika, afou to simulation synexise mexri to telos xwris na pagideutei kanena amaxi.   




---

## Monte Carlo runner (`monte_carlo.py`) – Nov 2026

Scenarios after the call with the professor (11 Nov): **S0A** normal traffic (70 %), **S0B** peak (+30 % → 91 %),
each one also with a **CRASH** and with **WORKS** (roadworks) → 6 scenarios.

Every run: 1 h warm-up with S0A traffic → 1 h scenario (measured) → 30 min clearance.
Each scenario runs 30 times. What changes per run: SUMO seed, Poisson arrivals of cars, and for the crash scenarios
the crash edge on the main road, the crash start time (5–20 min into the scenario) and its duration (15–40 min).
Run *i* uses the same seed and the same crash in S0A_CRASH and S0B_CRASH (fair comparison).

```
python monte_carlo.py                      # 6 scenarios x 30 runs
python monte_carlo.py --runs 3 --jobs 4    # quick test
python monte_carlo.py --gui --single S0B_CRASH 1
```
Results in `output/mc/`: `mc_runs.csv` (one row per run), `mc_summary.csv` (mean, std, 95 % CI per scenario),
`mc_results.json` (for the website), and the raw `tripinfo_<run>.xml` files (time loss, depart delay, CO2, fuel per vehicle).

**Ambulance fix:** the ambulance is added through TraCI (not the route file), so `--scale` can no longer delete it,
and if the entry road is blocked by the insertion queue it enters one edge further along the main road.




**IMPORTANT**

Run 1 of S0A_CRASH and run 1 of S0B_CRASH get the same seed and the same crash. The only difference between them is the traffic level, so the comparison is fair. Statisticians call this "common random numbers".


SOB WORKS looks better than SOB normal because there were less cars entering the simulation during the WORKS====>>>

This explains three odd results:


The Monte Carlo repeats each scenario 30 times with random seeds, arrival times and crash positions. It uses paired seeds across scenarios, and reports the mean with a 95% confidence interval.


WORKS looks better than the baseline: a closed lane lets even fewer main-road vehicles in. The main-road vehicles that did get in lost more time (340 s vs 309 s), but there were fewer of them, so the overall average went down. The worst delay happens outside the network, waiting to enter, and timeLoss doesn't count that.
S0B is only a little worse than S0A: the entrance is already full, so the extra 30% mostly waits outside.
Almost no buses: they use the same blocked entrance, so only 0–2 got in.

**Demand calibration (25 Nov 2026).** The quick test showed the main road lets through only ~870 veh/h
(~650 veh/h with the roadworks) while the route file sent ~3300 veh/h at 100 % → 38 % of the vehicles never entered.
`DEMAND_VPH` in `monte_carlo.py` now sets the main road to 1000 veh/h at 100 % (S0A ≈ 700, S0B ≈ 910) and the trucks
to 80 veh/h. Vehicles are counted by their *scheduled* departure and the results report **total delay =
waiting to enter (departDelay) + time lost inside the network (timeLoss)** – this is the number to use for costs.

## Website (Nov 2026)

- **Live simulation (hero):** every visit runs 1 h warm-up with S0A traffic (fast-forwarded, progress bar), then the chosen
  scenario live: traffic **S0A / S0B** × disruption **none / crash / works**, same demand, timings and random crash as
  `monte_carlo.py`. "▶ Από το step 0" shows the warm-up too. The browser engine is a simplified re-implementation; its
  delays are close to SUMO's but indicative.
- **Section 05 · Monte Carlo στο SUMO:** the real results of `python monte_carlo.py` (6 × 30 runs) from `results/`.
  To publish a new batch: copy `output/mc/mc_results.json`, `mc_summary.csv`, `mc_runs.csv` into `results/` and run
  `python tools/build_results.py` (writes `assets/mc_results.js`).
- **Code walkthrough** now shows `monte_carlo.py` (`python tools/build_data.py` refreshes it).

## Socio-economic KPIs and the partners' framework (`kpis.py`) – Dec 2026

`python kpis.py` reads `output/mc/<SCENARIO>/tripinfo_<run>.xml` + `run_<run>.json` (no new SUMO run) and writes to
`output/mc/`:

| file | content |
|---|---|
| `kpi_runs.csv`, `kpi_summary.csv` | physical KPIs per run / per scenario (delay, person-hours, VKT, VHT, speed, stops, main-corridor travel-time reliability, queue, ambulance, CO2, NOx, PMx, CO, HC, fuel) and the paired difference from the baseline |
| `framework_runs.csv` | **KPI 1–8 of the IFE BUT framework**, one row per pair "scenario run *i* vs reference run *i*", for the low / central / high unit values, with param hashes and the cost file's SHA-1 (traceability) |
| `framework_summary.csv` | the same, mean and 95 % CI (Student t) per comparison; KPI 7 as ratio of means with a bootstrap CI |
| `assessment_matrix.md` / `.csv` | the partners' **scenario assessment matrix** (S0 baseline · S1 · S2 · S2 + M1 · S2 + M2 …), ready to paste |
| `ilioupoli_results.xlsx` | **interactive Excel** (`excel_results.py`, needs `pip install openpyxl`): choose low / central / high / custom unit values on the *Values* sheet and the matrix, the sensitivity table, the charts and every per-run cost recalculate (all costs are Excel formulas) |

Framework mapping (S0 = reference, S1–S3 = disruptions, M1–M2 = mitigations):

| framework | our scenario | reference (same run number) |
|---|---|---|
| S0 | `S0A` (70 %), `S0B` (91 %) | – |
| S1 crash | `S0A_CRASH`, `S0B_CRASH` | `S0A`, `S0B` |
| S2 roadworks | `S0A_WORKS`, `S0B_WORKS` | `S0A`, `S0B` |
| S3 demand +30 % | `S0B` | `S0A` (different vehicles → *unmatched*, delay-based, flagged) |
| S2 + M1 signal retiming | `S0B_WORKS_M1` | `S0B`; disruption cost C_D from `S0B_WORKS` |
| S2 + M2 diversion | `S0B_WORKS_M2` | `S0B`; disruption cost C_D from `S0B_WORKS` |

Formulas (t_i = duration + departDelay of trip *i*; run *i* of a scenario and of its reference have the same vehicles,
so trips are matched one to one by vehicle id):
KPI 1 ΔD = Σ(t_i,s − t_i,0)/3600 [veh·h] (P = cars, F = trucks) · KPI 2 ΔT% = (T̄s − T̄0)/T̄0·100 ·
KPI 3 queue on the main corridor incl. spill-back beyond the network edge, mean / P95 / max [veh, m] ·
KPI 4 C_P = ΔD_P·O_P·VOT_P · KPI 5 C_F = ΔD_F·VOT_F · KPI 6 C_CO2 = (E_s − E_0)/1000·p_CO2 ·
C_total = C_P + C_F + C_CO2 (nothing else, so nothing is counted twice; bus passengers as a separate line) ·
KPI 7 R = (C_D − C_M)/C_D·100 (only if C_D > 0) · KPI 8 C_residual = C_M, avoided cost = C_D − C_M.

**Greek unit values – `costs_greece.json`** (EUR, 2016 prices, low / central / high; sources and notes inside the file):

| value | low | central | high | source |
|---|---|---|---|---|
| value of time, car occupant [EUR/person·h] | 4.10 | 6.74 | 9.00 | NTUA 2024 *The Impact of Ridesharing Services in Athens*, Table 5.4 (EU Handbook 2019 values for Greece: work 9, other 4.1) |
| car occupancy [persons/car] | 1.2 | 1.2 | 1.3 | NTUA 2024 §4.1.2 (Athens 1.2, IBI & NAMA 2009); EEA urban trips ≈ 1.3 |
| freight delay [EUR/truck·h] | 6.63 | 11.60 | 23.21 | HEATCO D5 Table 0.5, Greece road 2.55 EUR₂₀₀₂/t·h × HICP 1.30 × load 2 / 3.5 / 7 t (load = assumption) |
| CO₂ shadow price [EUR/t] | 100 | 182 | 250 | EU Handbook 2019 central · EIB/EU shadow cost 2026 (CINEA CEF-T guide) · EIB 2030 |

**First results** (`results/assessment_matrix.md`, from the 29 Nov batch – before the queue measurement and the truck
emission classes; M1/M2 need the new batch): peak roadworks S2 (`S0B_WORKS` vs `S0B`) ΔD = 84.9 veh·h [74.3, 95.6],
ΔT = +79 %, selected cost ≈ 732 EUR per hour of roadworks (range 442–1,076 EUR with the low / high unit values).

## Mitigations M1 / M2, queue (KPI 3) and traceability (`monte_carlo.py`) – Dec 2026

- **M1 – signal retiming** (`S0B_WORKS_M1`): when the roadworks start, the first traffic light on the main road after
  the roadworks (found automatically from `getControlledLinks`) gets a new program "M1": `M1_GREEN_SHIFT` = 12 s more
  green for the main road, taken from the side street (minimum 15 s), same 90 s cycle (39/6/39/6 → 51/6/27/6).
  After the ambulance's green wave the light goes back to "M1", not to "0".
- **M2 – diversion signs** (`S0B_WORKS_M2`): `M2_SHARE` = 30 % of the `main_stubborn` drivers whose route crosses the
  roadworks take the fastest route that avoids them (`setAdaptedTraveltime` + `rerouteTraveltime`); trucks and buses
  stay on the main road, GPS drivers reroute anyway. Who follows the signs is fixed by seed + vehicle id (reproducible).
  Diverted cars are magenta in sumo-gui.
- **KPI 3 queue**: every 10 s of the scenario hour, stopped vehicles (< 0.1 m/s) on the main corridor + main-road
  vehicles still waiting to enter the network; in vehicles and metres (length + 2.5 m); network-wide every 30 s.
- **Traceability**: every `run_<run>.json` stores the full parameter set, `param_hash`, `common_hash` (settings shared
  by all scenarios), `MODEL_VERSION`, the SHA-1 of `monte_carlo.py`, of the network / route / config files, and the
  SUMO version. A finished run is reused only if its `param_hash` equals the current one, so after a change of
  settings `python monte_carlo.py` redoes exactly the runs that are out of date. `kpis.py` warns when a scenario and
  its reference were made with different settings.
- **Emission classes**: until Dec 2026 no vType had an `emissionClass` and trucks were `vClass="passenger"`, so trucks
  emitted as petrol cars. `EMISSION_CLASS` now sets HBEFA 4 classes; the new batch is needed for correct truck / bus CO₂.

```
python monte_carlo.py                 # 8 scenarios x 30 runs (old runs are redone automatically)
python kpis.py                        # KPIs, framework KPI 1-8, assessment matrix  -> output/mc/
python monte_carlo.py --gui --single S0B_WORKS_M1 1    # watch M1 (or _M2) in sumo-gui
```
To publish: copy `output/mc/mc_results.json`, `mc_summary.csv`, `mc_runs.csv`, `framework_*.csv`,
`assessment_matrix.*`, `ilioupoli_results.xlsx` into `results/` and run `python tools/build_results.py` (the website shows M1/M2 when present).

## Vulnerability map – which street closure hurts most (`vulnerability.py`) – Dec 2026

One street segment (an OSM way piece, both directions) is closed for one hour at a time and the cost of the closure
is mapped. Demand = the normal traffic of `monte_carlo.py` (S0A, 70 %) + `BG_VPH` = 400 veh/h of synthetic
neighbourhood traffic whose origins / destinations are sampled from `osm.trips.xml` (fixed seed, so every street
carries some traffic). There are no traffic counts: the map **ranks** streets, it is not a forecast.

1. **Screening** (no SUMO, a few seconds): every trip of one normal hour is routed on free-flow travel times with and
   without the segment; extra vehicle-hours × `costs_greece.json` (central) = € per hour of closure. A lower bound
   (no congestion); it picks the `TOP` = 60 segments for step 2 and maps the whole network.
2. **SUMO scan** (5 baseline + 60 × 5 closure runs, about 30–60 min with `--jobs 4`): the segment's lanes are closed
   for 3600–7200 s; drivers whose route uses it are rerouted when it closes and when they enter. Cost = framework
   KPI 1, 4–6 of `kpis.py` against the baseline run with the same seed (matched trips), mean and 95 % CI.
3. Trips that cannot be made while a street is closed (they start or end on it, or have no other way) are counted,
   not valued, in both steps. The four pieces at Πλ. 28ης Οκτωβρίου where the corridor flows have **no other way
   inside the model** are drawn hatched and not valued: a larger network is needed for them. Streets at the border of
   the model and the entry / exit streets of the flows are not closed.

```
python vulnerability.py screen        # step 1 -> output/vuln/heatmap_screening.html / .png, screening.csv
python vulnerability.py run           # step 2 (finished runs are skipped; --top 60 --runs 5 --jobs 4)
python vulnerability.py map           # maps -> output/vuln/heatmap.html / .png, vulnerability.csv
python vulnerability.py --gui --one 842961266#1 1     # watch one closure in sumo-gui (closes at 3600 s)
```
Map text is in English (street names in Greek and in Latin letters); the PNG is 7.2 in wide (a page width).
