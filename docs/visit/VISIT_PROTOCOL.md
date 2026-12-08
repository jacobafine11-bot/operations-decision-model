# Visit protocol: timing a small distributor

How industrial engineers run a time study, cut down for one or two observers at a small warehouse.

## Before the visit
- Owner's permission in writing. Tell the crew it measures the process, not people. Initials or worker
  IDs only on the sheets; no names.
- Walk the floor once with the owner. Write the start and end of each step as something you can see:
  - **Order arrives:** the moment the order is released to the floor (printed, on the screen, in a wave).
  - **Picking:** picker takes the pick list -> tote or cart set down at packing.
  - **Packing:** packer picks up the tote -> box sealed and labeled.
  - **Loading:** box picked up from the packing table -> box on the truck or pallet.
- Ask whether their system already records any of these moments (scans, printed times). If it does, use
  the export and use the stopwatch only to check it (C-002: whole-second timestamps bias short tasks).

## How many observations, and why
- **Work speed per station:** to know the average within +/-10% at 90% confidence,
  n = (1.645 x cv / 0.10)^2, where cv is the variability of the work time from the pilot.
  cv 0.6 -> 98 jobs; 0.8 -> 174; 1.0 -> 271. Plan on **300 per station** in the build sessions.
- **Why 300 and not 100:** with the model's own range code on a three-station example, 100 jobs per
  station left 10% of plausible inputs past capacity (no upper limit on the wait); 300 left under 1%.
- **Arrivals:** the rate's error is about 1 / sqrt(orders), so 300 orders gives about +/-6%.
- At about 17 orders an hour that is roughly 18 hours of build time: **1 pilot, 4 build and 3 or more test
  sessions of about 6 hours.**
- One person cannot time three stations for every order. Use the company's timestamps where they exist,
  bring a second person, or accept that time through the operation (V1) cannot be scored.

## On the day
- Fill one timing sheet per station. Clock time to the second, from one synced watch or phone.
- Every 30 minutes, fill the presence block: who is at each station, and why if someone is missing.
- Write down waves (many orders released at once) with one release ID for the whole wave.
- Note anything unusual (late truck, system down) in the note column. Do not drop those orders.

## After
- Type the sheets into the two CSV templates. Run the portal's Data pipeline page on the orders file.
- Run `python analysis/visit_score.py orders.csv presence.csv` only after the last test session is typed.
