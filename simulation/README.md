# PFC/ECN teaching simulation

Run:

```bash
python -m simulation.pfc_ecn_model
```

Outputs:

- `results/summary.md`
- `results/scenarios.csv`

## What it is

A small fluid queue model of a 2:1 incast:

- two 10G senders into one 10G egress port;
- a single FIFO buffer;
- PFC XOFF/XON thresholds with a reaction delay and modeled pause frames;
- ECN marking between configured thresholds;
- a proportional DCQCN-like sender-rate reaction.

It exists to make the mechanism concrete and to produce hypotheses for the
hardware experiment. It is **not** a protocol-accurate simulator and is not a
substitute for a PFC/ECN-capable switch plus real RoCE NICs.

## Parameters worth changing

- buffer size / PFC thresholds: how shallow is the queue, where does PFC fire?
- ECN min/max: how early does the sender slow down?
- `pfc_reaction_ms`: how much overshoot above XOFF?
- `ecn_decrease_per_update`: how aggressive is the rate reaction?
- `duration_ms`: longer runs show steady-state oscillation better.

## Hard rule

Every result is labeled `SIMULATION ONLY`. Do not copy these numbers into
`results/` as measured data, and do not present them as evidence that PFC or
ECN was configured on a physical network.

