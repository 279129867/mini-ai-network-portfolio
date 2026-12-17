# PFC/ECN teaching simulation — summary

> **SIMULATION ONLY.** These numbers come from a fluid queue model. They are not hardware measurements and must not be used as evidence that PFC/ECN was tested on a real network.

Model: two 10G senders, one 10G egress port, 1 MB buffer, FIFO queue, 0.1 ms time step, 500 ms run. The queue is configured with a 65% PFC XOFF threshold and a 35% resume threshold. The ECN/DCQCN reaction is a proportional teaching approximation, not a protocol implementation.

| Scenario | PFC | ECN min/max | Throughput (Gbps) | Drop % of offered | PFC pause frames | PFC paused ms | ECN marks | Max queue % | Avg sender Gbps |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| No PFC, no ECN | off | - | 10.00 | 49.9 | 0 | 0.0 | 0 | 100.0 | 10.00 |
| PFC only | on | - | 10.00 | 0.0 | 417 | 249.8 | 0 | 75.0 | 10.00 |
| ECN early threshold | off | 10/35% | 9.77 | 0.0 | 0 | 0.0 | 8825 | 71.3 | 4.88 |
| ECN balanced threshold | off | 20/45% | 9.73 | 0.0 | 0 | 0.0 | 9706 | 81.3 | 4.87 |
| ECN late threshold | off | 35/60% | 9.72 | 0.0 | 0 | 0.0 | 10198 | 96.3 | 4.86 |
| PFC + ECN balanced | on | 20/45% | 9.75 | 0.0 | 1 | 0.6 | 9642 | 67.8 | 4.89 |
| PFC + ECN late | on | 35/60% | 9.75 | 0.0 | 2 | 1.2 | 10144 | 73.0 | 4.89 |

## How to read this

- **No PFC/ECN:** the egress queue overflows; the receiver sees drops while the link still reports line-rate service. Loss is the control mechanism, which is exactly what a lossless transport cannot rely on.
- **PFC only:** pause signaling trades drops for backpressure. Watch the pause-frame count, paused time and queue overshoot; PFC has no notion of a fair rate, so it can block unrelated traffic (head-of-line).
- **ECN only:** congestion is signaled before the queue fills. The sender rate drops and throughput can fall below line rate; the value is avoiding loss and reducing pause pressure, not maximizing one flow.
- **PFC + ECN:** ECN should do most of the rate control and PFC should be a safety net. The model shows why thresholds must be commissioned together: an ECN threshold above the PFC threshold leaves PFC to do the work.

The exact numbers are sensitive to buffer size, threshold, reaction time and DCQCN parameters. Treat this as a hypothesis generator for the hardware experiment, not as a capacity plan.
