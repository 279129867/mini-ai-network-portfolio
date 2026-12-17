# RoCE Counter Alert

> DEMO FIXTURE DATA — synthetic values for workflow validation only; not measured on production hardware.

## Summary

- Counter checks: **10**
- Alerts: **4**
- Missing counters: **0**

| Device | Interface | Counter | Before | After | Delta | Threshold | Status |
| --- | --- | --- | --- | --- | --- | --- | --- |
| host-a | ens3f0 | rx_pause | 1200 | 8200 | 7000 | 1000 | alert |
| host-a | ens3f0 | rx_discards | 0 | 5 | 5 | 0 | alert |
| host-a | ens3f0 | rx_out_of_buffer | 0 | 20 | 20 | 10 | alert |
| host-a | ens3f0 | tx_discards | 0 | 1 | 1 | 0 | alert |
| host-a | ens3f0 | tx_pause | 0 | 0 | 0 | 0 | ok |
| host-b | ens3f0 | rx_pause | 200 | 210 | 10 | 1000 | ok |
| host-b | ens3f0 | rx_discards | 0 | 0 | 0 | 0 | ok |
| host-b | ens3f0 | rx_out_of_buffer | 0 | 0 | 0 | 10 | ok |
| host-b | ens3f0 | tx_discards | 0 | 0 | 0 | 0 | ok |
| host-b | ens3f0 | tx_pause | 0 | 0 | 0 | 0 | ok |

Alerts use `delta > threshold`; a threshold of 0 means any positive increase is an alert. Counters are cumulative, so this tool always compares two samples. A negative delta is reported as `reset` and is not treated as an alert.

On a real host, sample twice with an interval. `rx_pause` alone is not proof of a problem: pair it with pause duration, `rx_discards`, `rx_out_of_buffer`, application throughput and switch-side counters.
