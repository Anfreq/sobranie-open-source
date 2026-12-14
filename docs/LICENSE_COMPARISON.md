# Choosing a license for SOBRANIE: MIT vs Apache-2.0 vs AGPL-3.0

*Engineering analysis, not legal advice. Dual licensing, a contributor agreement and trademark policy should be reviewed by a lawyer before a commercial launch.*

## Goals (from the owner)
1. Keep the ability to build a **paid PRO edition** and other commercial offerings.
2. Be a **real open-source project** other developers can learn from and contribute to (also a prerequisite for programs such as OpenAI's *Codex for Open Source*, which asks for active public open-source projects).
3. Do not make it trivial for someone to take the whole app, rebrand it, close the changes and compete.
4. Do not delay the Google Play release.

## At a glance
| | **MIT** | **Apache-2.0** | **AGPL-3.0** |
|---|---|---|---|
| Type | permissive | permissive | strong copyleft (network clause) |
| Use in closed commercial products | yes | yes | only if the *whole combined work* is also offered under AGPL, or you obtain a separate license from the owner |
| Must share modifications | no | no | **yes** — also when users only interact with a modified version over a network (hosted service) |
| Patent grant | none explicit | **explicit** + patent retaliation | explicit (section 11), similar to GPLv3 |
| Attribution / notices | keep copyright + license text | keep notices, mark changes, include NOTICE | keep notices, provide source, same license for derivatives |
| Trademark | not granted (not mentioned) | **explicitly not granted** (section 6) | not granted unless stated |
| Length / readability | ~170 words | ~4,000 words | ~5,500 words |
| OSI-approved / "open source" | yes | yes | yes |
| Owner can also sell commercial licenses | yes (but nothing to sell: anyone already has full rights) | yes (same) | **yes, if the owner holds the copyright of everything** (needs CLA/DCO+) — classic dual licensing |
| Typical community perception | very friendly; maximum adoption | friendly; common in company-backed projects | respected by many, avoided by some companies (policy: "no AGPL") |

## What each means for SOBRANIE
### MIT
- **Pro:** simplest, maximum adoption and contributions, no friction with app stores or other licenses.
- **Con:** anyone — including a competitor — may fork the whole product, rename it, add their own PRO tier and never share changes. Nothing protects the paid PRO idea except being faster/better and owning the brand.
- **Fit:** good if the project is mainly a gift to the community / a portfolio, and revenue comes from services, hosting, support or an *unreleased* closed PRO module.

### Apache-2.0
- **Pro:** same freedom as MIT **plus** an explicit patent license and a clear trademark clause; companies are comfortable with it. Compatible with GPLv3/AGPLv3 projects (one-way).
- **Con:** same competitive exposure as MIT; slightly more paperwork (NOTICE, change notices).
- **Fit:** best permissive choice if you expect contributions from companies or want patent clarity.

### AGPL-3.0
- **Pro:** closes the "SaaS loophole": a company that runs a modified SOBRANIE as a service must publish its changes under AGPL — this discourages closed clones. Because *you* are the sole copyright holder, you can additionally **sell a commercial license** (to organizations that cannot use AGPL) and keep a **closed PRO module** developed only by you. Strong signal of a genuine open-source project.
- **Con:** some companies refuse AGPL, so fewer corporate contributors; dual licensing requires that every contribution comes with the right to relicense (CLA, or DCO plus a written relicensing grant) — otherwise you lose the ability to sell exceptions. App-store distribution of third-party AGPL forks can be awkward (that does not restrict *you* as owner, but affects forks). Needs care with incompatible dependencies (current ones — MapLibre, Leaflet: BSD; Playwright: Apache-2.0 — are compatible).
- **Fit:** best match for "open code + protect the commercial path".

## Paid PRO without trusting the client
Whatever license you choose, in an open codebase **anything checked only in the browser can be bypassed**. PRO must be enforced on the server: entitlements in the database (`pro_entitlements`, `is_pro()`), checked by RLS/RPC. Options:
1. **Open core**: public repo contains everything except an optional PRO module in a private repository (cleanest with MIT/Apache; also works with AGPL).
2. **Dual license**: AGPL for the community + commercial license for organizations (needs sole copyright).
3. **Hosted service**: code is open; you sell the convenience of the operated service and support.
Combine with a **trademark policy**: the name "Sobranie", the ΙΧΘΥΣ mark and "Ihti" are not licensed with the code, so forks must rebrand.

## Practical notes
- **Relicensing later:** versions already published stay under the license they were published with. Moving from permissive to AGPL later is possible for *new* versions only if all contributors agree or you hold their rights — so choose before accepting outside contributions.
- **Contributions:** this repository asks for `Signed-off-by` (DCO) and states that the owner may also distribute contributions under other terms; a formal CLA is recommended if you choose AGPL + commercial licensing.
- **Google Play:** the owner can ship the app under any license he holds copyright for. Using third-party AGPL code inside the Play app would be a problem; the dependency set today does not include any.
- **No effect on the privacy/safety work:** the license does not change the need for server-side security (see `SECURITY.md`).

## Questions the owner has to answer
1. Will there ever be a **paid PRO edition or commercial licensing** built on this code? (yes → AGPL + contributor agreement, or open core)
2. Is **broad adoption by companies** more important than protection against closed forks? (yes → Apache-2.0)
3. Is the repository mainly a **gift/portfolio** with revenue elsewhere? (yes → MIT or Apache-2.0)
4. Do you want a **patent grant** from contributors? (Apache-2.0 or AGPL-3.0; MIT has none)
5. Does the Google Play or App Store distribution plan include **third-party code under incompatible terms**? (today: no AGPL dependencies; MapLibre BSD-3, Leaflet BSD-2)
Whatever is chosen, the name, the ΙΧΘΥΣ mark and the assistant character stay outside the license (trademark/brand policy).

## Recommendation
**AGPL-3.0 + a contributor agreement + closed PRO module/commercial license option + trademark policy.**
Choose **Apache-2.0** instead if broad corporate adoption matters more than protection from closed clones. Choose **MIT** only if you do not plan to monetize through the code itself.
Final decision belongs to the owner. This repository ships **without a `LICENSE` file** until it is made; the maintainers add the chosen text as `LICENSE` (texts are kept in the private repository).
