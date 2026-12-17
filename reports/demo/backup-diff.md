# Config Backup & Diff

> DEMO FIXTURE DATA — synthetic values for workflow validation only; not measured on production hardware.

## Summary

| Device | Status | Added | Removed | Previous | Current |
| --- | --- | --- | --- | --- | --- |
| leaf1 | changed | 1 | 0 | 20260101T000000Z.cfg | 20260101T000500Z.cfg |
| leaf2 | unchanged | 0 | 0 | 20260101T000000Z.cfg | 20260101T000500Z.cfg |

## leaf1

Previous snapshot: `20260101T000000Z.cfg`  
Current snapshot: `20260101T000500Z.cfg`  
Added: 1, removed: 0

```diff
--- 20260101T000000Z.cfg
+++ 20260101T000500Z.cfg
@@ -34,6 +34,7 @@
    vxlan udp-port 4789
    vxlan vlan 10 vni 10010
    vxlan vlan 20 vni 10020
+   vxlan flood vtep 10.255.0.2
 !
 ip routing
 !
```

## leaf2

No textual change from the previous snapshot.

---

This report compares text only. It does not validate whether the configuration is semantically correct or safe to deploy.
