# Results directory

This directory is for **real measurements** from your own two hosts.

- `soft-roce-results.template.csv` — fill this in after running the Soft-RoCE
  matrix on host-a/host-b (see `lab/soft-roce/README.md`).
- `pfc-ecn-hardware-results.template.csv` — the schema to use later if you
  upgrade to the hardware tier with a PFC/ECN-capable switch.
- `network/` — put saved `show` command outputs from the Containerlab or
  physical network acceptance run here.

Simulation output belongs in `simulation/results/`. Do not copy simulated
numbers into these files and call them measurements.

Soft-RoCE is real soft-RoCE, but it is **not** hardware PFC/ECN. The
hardware CSV must only be filled when a real RoCE NIC and a PFC/ECN-capable
switch are in the path.

## Minimum metadata for every run

- date/time in UTC
- host names, OS and kernel
- NIC model and driver (or `rxe` for Soft-RoCE)
- link speed and MTU
- switch model, firmware and PFC/ECN configuration (hardware runs)
- perftest command, message size, QPs, duration, repetitions
- raw command output / evidence directory

