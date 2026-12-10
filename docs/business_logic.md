# Business logic

## When to call (`domain/call_planner.py`)
- Priority = due replenishment value × recency (days since last order ÷ purchase frequency, max 3) × segment weight (High 1.3, Medium 1.0, Low and Rural 0.8) × share of due items in stock.
- Not dialled: Do-Not-Call, open complaint (a person calls), credit hold.
- Each call goes in the retailer's preferred window, in the least-loaded half hour. Two attempts a day at most.

## What to recommend (`domain/recommender.py`)
- expected cycle quantity = average monthly × frequency days ÷ 30
- effective last quantity = max(last, half the expected cycle quantity)
- due score = min(days since last order ÷ (30 × effective last ÷ average monthly), 3)
- Due at 0.8 or more, ranked by due score × line value. An out-of-stock item is replaced by an in-stock one from the same product, category or brand.

## How much
Average of expected cycle quantity and last order, kept within 0.5-1.5× of the larger of the last two orders, then bounded by MOQ and stock.

## When to cross-sell or upsell
- After the retailer's own items, only if they are engaged, and only in-stock SKUs.
- Candidates come from the retailer's `Cross_Sell_Opportunity`, ranked by segment peers' buying and preferred brands.
- One cross-sell and one upsell at most, with a reason. A "no" is accepted.

## Quantities and packs
- "10 litre Saffola Gold": packs are chosen from what the shop has bought before; if both or neither, the agent asks.
- Boxes, cases, peti, patti: always ask. No conversion exists in the data.
- "A few more", "thoda zyada": always ask.
- Over stock: state the limit and ask; the quantity is never silently reduced.

## When to escalate (`domain/escalation.py`)
Request for a person, complaint, discount or scheme or credit request, credit hold, speech not understood twice, anger, wrong party, order above 3× typical value (flagged, not blocked), out-of-scope question.

## Outcomes
ORDER_PLACED, CALLBACK, DECLINED, ALREADY_ORDERED_OFFLINE, ESCALATED, WRONG_PARTY, DNC, NO_ORDER_INSIGHT.

Each order line carries a source (replenishment, retailer request, cross-sell, upsell) so uplift can be attributed.
