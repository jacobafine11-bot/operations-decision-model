# Scope: distribution warehouses only (decided 2026-12-08)

**Research question (reworded 2026-12-08):** How can a general mathematical model, built from a distribution
warehouse's own order, staffing and inventory data, decide whether a change is worth making in dollars per year,
and when is a change in inventory or warehouse operations a better investment than automation?

Standing decisions: automation stays a model option; C-019 is the default after-wave station rule.

From here on the model is for **distributors and their warehouses**: goods come in on trucks, are stored,
picked to customer orders, packed and loaded out. Factories, assembly lines and job shops are out of scope.
Past factory, call-center and restaurant work (C-006 to C-008, C-013 factory half, Tyler's Grill, Olist queue)
stays in the record as history. It is not extended and is not cited as evidence for distribution.

## The operation the model has to describe
| Area | What happens | What professionals measure |
|---|---|---|
| Inbound | Trucks arrive, wait for a dock door, are unloaded by forklift, checked, put away | Dock-to-stock time (hours from arrival to stock usable) |
| Storage and replenishment | Forward pick slots refilled from reserve, usually by forklift | Inventory accuracy; capacity used |
| Picking | Picker travels to each location and picks; travel is about half of picking time | Lines picked per labor hour; picking accuracy |
| Packing and staging | Orders checked, packed, staged by route or carrier | Orders shipped complete |
| Loading | Staged orders loaded onto the truck before it leaves | **On-time shipments** (shipped by the planned time), the most-used DC metric |
| Inventory | Forecast demand, decide when and how much to reorder from suppliers | Fill rate; lost sales; days of supply; holding cost |

## What the model has and what it is missing (ranked by likely value)
1. **Reorder point and supplier lead time.** The current stock rule (D11, D13-D15) sets one week's
   order-up-to level as if stock arrives instantly. A distributor reorders from suppliers with lead time,
   order quantities and case packs: stock must cover demand over lead time plus review period. The inventory
   change was worth 25x the best flow change on the case company, so this is the biggest gap.
2. **Deadlines, not averages.** The queueing side predicts average waits. A DC is judged on whether orders
   make the truck. Needed: the chance an order released at time t is loaded before its cutoff, using the
   time-varying (PSA) and wave (C-017/C-019) machinery already built.
3. **Shared resources.** Forklifts and dock doors serve unloading, putaway, replenishment and loading at
   once. The model treats stations as independent crews in a line. Needed: a shared pool with priorities.
4. **Who is actually working.** Absences were the largest unmodeled effect (C-018). The visit kit records it.
5. **Where picking time goes.** Re-slotting is currently a flat 15% speed-up assumption. It should come from
   travel distance (fast movers near the dock), which can be measured.

## Data this needs
Online Retail II has sales only: no stock levels, receipts, lead times or truck times. Next datasets must
add at least one of: purchase orders and receipts (lead time), stock on hand (censoring), truck departure
times and cutoffs. The visit kit should add receiving and truck departure to its sheets.

Each change follows the existing rules: mechanism first, pre-registered, tested once on data not used to build it.
