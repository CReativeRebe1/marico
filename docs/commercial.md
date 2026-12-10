# Commercial case, compliance and roadmap

## Position
Marico Saathi is an AI order-taking layer for Project SETU's expanded reach. It covers missed salesman visits and long-tail outlets. It adds to the field force and does not replace it.

## Evidence
- Marico management, November 2026: SETU phase 1 about 70% complete, direct distribution up more than 1.5×, 1-2% extra structural growth; SETU 2.0 to use technology and AI-enabled execution. [Report of the call](https://www.multibagg.ai/market-pulse/articles/marico-setu-structural-growth-india-concall-cmw4wn5x5001n2bmv1b7iz4r1) (secondary source).
- Bizom × SquadStack voice-AI proof of concept: 14,000+ outlets dialled, 88% connected, 1,500+ orders worth ₹16 lakh in one month. [CXOToday](https://cxotoday.com/media-coverage/bizom-partners-with-squadstack-ai-to-bring-voice-ai-ordering-to-indias-kirana-stores/) (vendor-announced, a different category, not audited).

## Illustrative monthly impact (all inputs are assumptions)
1 lakh outlets, 2 connected calls each, 12% conversion, ₹5,946 order value:

| Measure | Value |
|---|---|
| Orders | 24,000 |
| Order value | ₹14.3 crore |
| Incremental, if 40% would otherwise be lost | ₹5.7 crore |
| AI running cost | ₹17.5 lakh |
| Cost per call, AI vs person | ₹8.75 vs ₹12.50 |
| AI cost per order | about ₹73 (1.2% of order value) |

The case rests on recovered orders more than on the per-call saving. Cost excludes build, integration and supervision. Edit every input on the Business Case page.

## Compliance
- Treat the calls as promotional (140-series) until counsel confirms otherwise. We could not confirm that an FMCG company may use the 1600/1601 service series.
- Declare auto-dialled and AI-voice campaigns and numbers to the telecom provider first.
- The TCCCPR Third Amendment (reported dated 18 September 2026) reportedly acts on 3 unique complaints in 10 days for AI-flagged numbers. Its commencement date is unconfirmed.
- DPDP: recorded consent, recording disclosure, purpose limits, instant opt-out. The greeting must disclose that the call is automated and recorded before any real pilot.

These TRAI points come from secondary reporting, not the gazette.

## Roadmap
| Stage | Scope | KPIs |
|---|---|---|
| Pilot, 8 weeks | 1 distributor, Hindi plus 1 South Indian language, A/B against human calling | Connect rate, conversion, order value, lines per order, cost per order, complaints |
| Regional, 6 months | 10-20 distributors, all languages, live DMS | Incremental sales per outlet, accuracy, escalation rate |
| National, 12 months+ | Orchestrator, self-hosted speech, SETU 2.0 dashboards | Coverage, cost to serve, retention, field time freed |

## Risks
| Risk | Mitigation |
|---|---|
| Mis-captured orders | Read-back and confirmation gate; slip with a modify reply |
| Spam flags | Windows, attempt caps, instant opt-out, complaint monitoring |
| Channel conflict | Missed beats and long tail only; credit the rep's territory |
| Noise and dialects | Keyterms, ask twice then hand over |
| Stale stock or credit | Check the DMS at confirmation time |
| Vendor outage | Fallback provider; queue a callback |
