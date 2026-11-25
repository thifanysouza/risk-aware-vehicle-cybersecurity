# References

Last verification: 25 November 2026. Bibliographic data were checked against the
official arXiv, USENIX, CARLA and GitHub pages. Software references are
separated from scientific references.

## Scientific references

### S1 — SoK: Kicking CAN Down the Road

Khaled Serag, Zhaozhou Tang, Sungwoo Kim, Vireshwar Kumar, Dave Jing Tian,
Saman Zonouz, Raheem Beyah, Z. Berkay Celik, Dongyan Xu. “SoK: Kicking CAN Down
the Road. Systematizing CAN Security Knowledge.” arXiv:2510.02960, v5,
25 September 2026. To appear in NDSS 2027.
DOI: 10.48550/arXiv.2510.02960. Related DOI: 10.14722/ndss.2027.230993.
URL: https://arxiv.org/abs/2510.02960

Use in this project: taxonomy I4 (Impersonation & Replay), A1 (ECU
Functionality Disabling), A2 (Sybil Exhaustion), DI2/DI4, and the distinction
between detection and prevention. The v5 revision is fixed because it
classifies replay as I4 and treats request-overwhelming as an A1 variant.

Note: the arXiv export splits “Dave” and “Tian”; the author list above follows
the rendered arXiv page (`Dave (Jing) Tian`).

### S2 — RAIL

Dawood Wasif, Terrence J. Moore, Seunghyun Yoon, Hyuk Lim, Dan Dongseong Kim,
Frederica F. Nelson, Jin-Hee Cho. “RAIL: Risk-Aware Human-in-the-Loop Framework
with Adaptive Intrusion Response for Autonomous Vehicles.” In *4th USENIX
Symposium on Vehicle Security and Privacy (VehicleSec 26)*, Baltimore, MD,
August 2026, pp. 371–388. USENIX Association. ISBN 978-1-939133-56-4.
URL: https://www.usenix.org/conference/vehiclesec26/presentation/wasif-rail

Use: methodological reference for an interpretable intrusion risk index,
weighted Noisy-OR, curvature/TTC cues and graded authority. RAIL is not a
dependency and was not installed. Only the equations were reimplemented.

Note: the USENIX BibTeX record spells the third author “Seunghyun Lee”, while
the presentation page lists “Seunghyun Yoon”. This document follows the
presentation page and records the discrepancy rather than silently resolving it.

### S3 — CARLA

Alexey Dosovitskiy, German Ros, Felipe Codevilla, Antonio Lopez, Vladlen Koltun.
“CARLA: An Open Urban Driving Simulator.” In *Proceedings of the 1st Annual
Conference on Robot Learning (CoRL)*, PMLR 78, 2017, pp. 1–16.
URL: https://proceedings.mlr.press/v78/dosovitskiy17a.html

Use: simulator platform and sensor/actor API. The project fixes the simulator
at CARLA 0.9.15 (released 11 November 2023), not the current CARLA 1.0.

## Technical and software references

### T1 — Yes, CARLA CAN

Luigi Luz. *Yes, CARLA CAN: an automotive cybersecurity experimentation
platform extending CARLA with a virtual CAN bus.* GitHub repository, 2025–2026.
MIT License. Accepted for the Salão de Ferramentas of SBRC 2026.
URL: https://github.com/luigiluz/yes-carla-can

Use: original baseline, CARLA client, DBC, virtual CAN, original attack and IDS
modules, GUI and tests. The extension preserves the original MIT notice and
credits.

### T2 — RAIL source code

Dawood Wasif et al. *RAIL: Risk-Aware Human-in-the-Loop Framework for
Autonomous Vehicles.* GitHub repository, branch `main`.
MIT License. URL: https://github.com/dawoodwasif/RAIL

Use: inspection of `scripts/utils/iri_calculator.py` to reproduce the equations.
No RAIL package was installed or imported at runtime.

### T3 — CARLA 0.9.15 release

CARLA Team. *CARLA 0.9.15 release*, 11 November 2023.
URL: https://github.com/carla-simulator/carla/releases/tag/0.9.15

Use: fixed simulator version. CARLA source is MIT-licensed; CARLA assets and
third-party components retain their own terms.

### T4 — Linux SocketCAN

Linux kernel documentation. *SocketCAN — Linux CAN subsystem.*
URL: https://docs.kernel.org/networking/can.html

Use: `vcan0` virtual interface and CAN frame transport. No physical CAN
interface was used.

### T5 — python-can

python-can contributors. *python-can 4.6.1 documentation.* LGPL-3.0-only.
URL: https://python-can.readthedocs.io/

Use: SocketCAN send/receive in the original platform and experiments.

### T6 — cantools

cantools contributors. *cantools 40.7.1 documentation.* MIT.
URL: https://cantools.readthedocs.io/

Use: DBC parsing and CAN signal encoding/decoding.

### T7 — CARLA documentation

CARLA Team. *CARLA documentation.*
URL: https://carla.readthedocs.io/

Use: Python API, sensors, actors and synchronization.

## Reference-to-contribution map

| Contribution | Primary references |
|---|---|
| C1 Replay/authentication | S1 (I4/DI4), T1 |
| C2 ECU/access control | S1 (A1/DI4/DI2), T1 |
| C3 Sybil/sessions | S1 (A2/R7/DI4), T1 |
| C4 Risk monitoring | S2 (IRI/Noisy-OR/rCURV/rTTC), S1 |
| C5 Mitigation/authority | S2 (shields/blending), S1 |
| C6 Infrastructure/demo | T1, S3, T3, T4 |

## Licensing summary

| Component | License | Obligation |
|---|---|---|
| Yes, CARLA CAN | MIT | retain copyright and permission notice |
| This extension | MIT (inherited) | retain original notice and credits |
| CARLA 0.9.15 | MIT (code); assets may differ | retain notices; do not redistribute the simulator in the demo package |
| RAIL paper/code | MIT | citation and notice; code not redistributed |
| SoK | arXiv non-exclusive license | cite; do not redistribute the paper |
| python-can | LGPL-3.0-only | dynamic use; no vendoring |
| cantools | MIT | retain notice |
| NumPy | BSD-3-Clause | retain notice |
| Matplotlib | Matplotlib/PSF | retain notice |
| pygame | LGPL | dynamic use; no vendoring |
| PyYAML | MIT | retain notice |
| jsonschema | MIT | retain notice |
| can-utils | GPL-2.0 (system) | external system tool; not linked or redistributed |

No credentials, private keys or personal data are included in the repository or
in the portable package.
