# Port & Transceiver Inspection

> DEMO FIXTURE DATA — synthetic values for workflow validation only; not measured on production hardware.

## Summary

- Interfaces inspected: **8**
- Interfaces with at least one alert: **2**

## Interface status

| Device | Port | Description | Status | Speed | Media | Temp(C) | Rx(dBm) | Alerts |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| leaf1 | Ethernet1 | leaf1-spine1 | connected | 10G | 10GBASE-SR | 34.2 | -3.1 | OK |
| leaf1 | Ethernet2 | leaf1-spine2 | connected | 10G | 10GBASE-SR | 35.1 | -3.0 | OK |
| leaf1 | Ethernet3 | host1 | connected | 10G | 10GBASE-SR | 36.4 | -2.9 | OK |
| leaf1 | Ethernet4 | host2 | notconnect | 10G | 10GBASE-SR | 75.8 | -12.4 | status=notconnect; temp=75.8C > 70.0C; rx=-12.4dBm < -10.0dBm |
| leaf1 | Ethernet5 | uplink-spare | connected | 1G | N/A | - | - | speed=1G, expected 10G |
| leaf2 | Ethernet1 | leaf2-spine1 | connected | 10G | 10GBASE-SR | 33.1 | -3.2 | OK |
| leaf2 | Ethernet2 | leaf2-spine2 | connected | 10G | 10GBASE-SR | 34.0 | -3.1 | OK |
| leaf2 | Ethernet3 | host2 | connected | 10G | 10GBASE-SR | 35.2 | -3.0 | OK |

---

Thresholds: expected speed is per device; temperature and Rx-power limits are configurable. A port that is intentionally unused will still appear as an alert; review the inventory before raising tickets.
