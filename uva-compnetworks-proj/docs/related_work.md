# Related work and baseline numbers

Collected 2026-11-24 for the presentation. Markers: **[P]** read in the paper's
text/tables, **[F]** estimated from a figure, **[M]** from memory or a
secondary source (verify before putting on a slide).


## 0. Networking roots (fair queueing / virtual clock)

Added 2026-11-28 from memory **[M]**: standard, well-known citations, but
check the exact titles, venues and DOIs before putting them on a slide.

| Paper | Idea | Relevance |
|---|---|---|
| Demers, Keshav & Shenker, "Analysis and Simulation of a Fair Queueing Algorithm," SIGCOMM 1989 [M] | Per-flow fair sharing of a router link by serving packets in order of virtual finish time | Origin of fair queueing in packet networks |
| Zhang, "VirtualClock: A New Traffic Control Algorithm for Packet Switching Networks," SIGCOMM 1990 [M] | Each flow's packets stamped VC <- max(now, VC) + 1/rate; serve smallest stamp | Exactly the WVC rule (rate = weight) |
| Parekh & Gallager, "A Generalized Processor Sharing Approach to Flow Control in Integrated Services Networks: The Single-Node Case," IEEE/ACM ToN 1993 [M] | GPS / weighted fair queueing: weights give proportional shares with delay bounds | Theory behind weighted sharing |
| Jain, Chiu & Hawe, "A Quantitative Measure of Fairness and Discrimination for Resource Allocation in Shared Computer Systems," DEC TR-301, 1984 [M] | Jain's fairness index | The fairness metric we report |

"Parking lot" is a classic test topology from the congestion-control
literature (flows joining a shared path at different points); for the
on-chip / HPC version cite Abts & Weisser SC'07 and GSF Fig. 4 below.

## 1. Sharing Architecture (the setting)

| Paper | Setup | Key numbers | Relevance |
|---|---|---|---|
| Zhou & Wentzlaff, "The Sharing Architecture: Sub-Core Configurability for IaaS Clouds," ASPLOS 2014. [doi:10.1145/2541940.2541950](https://doi.org/10.1145/2541940.2541950), [PDF](https://parallel.princeton.edu/papers/sharing.pdf) | Slices and 64 KB L2 banks on several pipelined, switched 2D networks; three dedicated inter-slice networks (incl. a scalar operand network); "100's of Slices and Cache Banks" per chip. | Operand transfer: 2 cycles to a nearest neighbour + 1 cycle per extra hop [P]. Scalability study uses 1–8 slices per virtual core [P/F]. **Slices of a virtual core "need to be contiguous to reduce operand communication cost"; cache banks need not be** [P]. No NoC fairness analysis; interference is discussed only for LLC/DRAM [P]. | Motivation. **Our scattered-slice setting is a fragmentation scenario the paper avoids** (by rescheduling); scattered L2-bank traffic is the closest match in the paper itself. Say this explicitly on the slides. |
| Zhou & Wentzlaff, "MITTS," ISCA 2016. [PDF](https://parallel.princeton.edu/papers/yz_mitts.pdf) | Source-side traffic shaping for memory bandwidth; 25-core tape-out. | Up to 1.17× throughput, 1.52× fairness vs. conventional provisioning [P]. | Fairness by regulating at the source, the same idea as stamping at the NI (for memory, not the NoC). |
| Zhou, Hoffmann & Wentzlaff, "CASH," ISCA 2016. [PDF](https://parallel.princeton.edu/papers/yz_cash.pdf) | Runtime for sub-core configuration. | Slices need not be contiguous for correctness; fragmentation is handled by rescheduling [P]. | Context. |

## 2. NoC fairness / QoS baselines

| Paper | Setup | Key numbers | Relevance |
|---|---|---|---|
| Lee, Ng & Asanović, "Globally-Synchronized Frames (GSF)," ISCA 2008. [doi:10.1109/ISCA.2008.31](https://doi.org/10.1109/ISCA.2008.31), [PDF](https://people.eecs.berkeley.edu/~krste/papers/qos-isca2008.pdf) | Ideal rule **d = max(now, d_prev) + L/(ρC)**, the same as our WVC. Fig. 4: 4 flows merging on a line. Evaluation: BookSim 8×8 mesh, DOR, 6 VCs × 5 flits, 3-cycle routers. | RR: "throughput of a flow decreases exponentially as the number of hops increases" [P]; Fig. 4 RR ≈ 0.5/0.25/0.125/0.125 [F]; age-based gives equal shares, deadline-based gives weighted shares (0.30:0.50:0.15:0.05) [P]. GSF saturation cost ≤ 12.1% (uniform random 0.33 → 0.29 flits/node/cycle) [P]. | Directly validates our line result and our WVC rule. |
| Grot, Keckler & Mutlu, "Preemptive Virtual Clock (PVC)," MICRO 2009. [PDF](https://www.cs.utexas.edu/~cart/publications/PVC_MICRO09.pdf) | 64 / 256-node mesh, DOR, hotspot to a corner, 5M cycles. | Table 3, % of mean node throughput: **no QoS: min 2.1%, max 127.2%, std 45.7%** (≈ 61× max/min); WFQ 100.0/100.0/0.01; GSF 99.8/100.2/0.07 (total throughput 95.3%); PVC 98.7/101.7/0.78 (98.3%) [P]. | Best "baseline is unfair" number to cite. Their baseline uses locally fair matrix arbiters, not strict RR [P]. |
| Grot et al., "Kilo-NOC," ISCA 2011. [PDF](https://homepages.inf.ed.ac.uk/bgrot/pubs/KNOC_ISCA11.pdf) | 1024 tiles; QoS hardware only in shared-region columns. | −45% area, −29% power vs. QoS everywhere [P]; isolation **requires each VM's domain to be a single convex region** [P]. | Argument for the contiguous reference; fragmentation breaks this isolation. |
| Das, Mutlu, Moscibroda & Das, "Aérgia," ISCA 2010. [PDF](https://users.ece.cmu.edu/~omutlu/pub/aergia_isca10.pdf) | 8×8 mesh, 56 mixes. | vs RR: +10.3% weighted speedup, −30.8% unfairness [P]. | App-aware alternative. |
| Abts & Weisser, "Age-based packet arbitration in large-radix k-ary n-cubes," SC 2007. [doi:10.1145/1362622.1362630](https://doi.org/10.1145/1362622.1362630), [PDF](https://storage.googleapis.com/gweb-research2023-media/pubtools/pdf/33386.pdf) | Analysis on an 8-node line; Cray XT3 measurements. | RR, 7 senders to P7: P6 gets 1/2, P0 and P1 get 1/64 each, "a factor of 32" [P]. Age-based: avg latency 7301 → 5007 ns [P]. | Classic parking-lot derivation; our 0.25/0.25/0.5 is its k = 4 case. |
| Lee, Kim, Abts, Marty & Lee, "Probabilistic Distance-Based Arbitration," MICRO 2010. [abstract](https://research.google/pubs/probabilistic-distance-based-arbitration-providing-equality-of-service-for-many-core-cmps/) | Hop count as a proxy for age. | Claims near age-based fairness [abstract only, numbers not verified]. | Cheap alternative to age. |
| Zhang, "VirtualClock," SIGCOMM 1990, DOI 10.1145/99517.99525 [M] | Original per-flow stamp VC ← max(now, VC) + 1/rate. | — | Origin of WVC. |

## 3. Reference numbers for an 8×8 mesh

| Source | Number |
|---|---|
| Bisection bound, uniform random, k×k mesh (Dally & Towles) | 4/k = **0.5** flits/node/cycle for k = 8 [M] |
| Average hop count, uniform random | 2(k²−1)/(3k) ≈ 5.25 (≈ 5.33 excluding self-traffic) [M, derived] |
| GSF BookSim baseline (8×8, 3-cycle routers) | uniform random saturation **0.33**, transpose 0.15, nearest-neighbour 0.88 [P] |
| Jiang et al., BookSim 2.0, ISPASS 2013 ([PDF](https://icn.kaist.ac.kr/~jjk12/papers/2013ISPASS.pdf)) | age-based allocation +2–4% saturation throughput, 64-node mesh, DOR, UR [P] |

Our simulator saturates at ≈ 0.35–0.36 packets/slice/cycle with intra-tenant
uniform traffic on a fragmented allocation: 70% of the bisection bound, a
little above GSF's 0.33 (1-cycle routers, single-flit packets). Note our
traffic stays inside each tenant, so it is not exactly uniform random.

## 4. Fragmented vs contiguous placement

| Paper | Numbers |
|---|---|
| Das et al., "Application-to-core mapping policies to reduce memory system interference," HPCA 2013 ([PDF](https://www.pdl.cmu.edu/ftp/NVM/a2c-hpca13.pdf)) | best of 576 mappings 24% faster than the worst; clustering + balancing: +16.7% throughput, −22.4% unfairness, −52.3% NoC power [P] |
| Kilo-NOC (above) | convex domains needed for isolation [P] |

No paper found that directly measures per-tenant NoC throughput for scattered
vs. contiguous sub-core slices.

## 5. Hardware details of GSF and PVC (verified 2026-11-29, read in the PDFs)

| | GSF (ISCA'08) | PVC (MICRO'09) | Our stateless-router WVC |
|---|---|---|---|
| Router state | No per-flow state; local copy of the head-frame pointer HF; frame number (mod W, ⌈log2 W⌉ bits) per VC; VC0 reserved for head-frame packets (§4.1, Fig. 7) | Per flow: per-output bandwidth counters + rate + reserved-bandwidth registers = 7 × 16-bit registers per flow; coarsening mask; Min/Max priority registers per output (§3.3, §5.6) | None |
| Source / NI state | Per flow: R_i, C_i, IF_i, HF, epoch timer + source queue (Table 1) | Retransmission window, 30 flits (64 nodes) / 60 flits (256 nodes) (§3.1, Table 2) | One W-bit virtual clock + W-bit time counter per NI |
| Priority in router | (frame_num − HF) mod W, FIFO within a frame (§3.2, §4.1) | Flow's per-output bandwidth counter, masked and scaled by its rate (§3.3); preemption with a kill wire + ACK/NACK network | Smallest W-bit stamp |
| Per-flit bits | Frame number, ⌈log2 W⌉ bits (§3.3) (W = number of VCs, 6 by default) | Flow ID (width not stated) | W-bit stamp (16–32 bits) |
| Counter bounding | Modular frame numbers, W-frame window, shift every e_MAX cycles or early via a global barrier network; F = 1000 flits (§3.2–3.4, Table 2) | Fixed 50,000-cycle frame; all counters reset synchronously chip-wide (§3.1, §3.2.2, §4) | None yet; needs a periodic synchronized reset |
| Global signals | Global barrier network (single-wire aggregation tree) (§4.2) | Synchronous counter clear; separate ACK/NACK network (§3.1) | Synchronized time base + (future) periodic reset |
| Reported hardware cost | No area / power / timing numbers; barrier "single wire … minimal logic" (§3.4); saturation throughput −1.1% to −12.1% vs iSlip (Fig. 9) | Storage 1.8× (64 nodes) / 3.4× (256 nodes) of a no-QoS router (Table 6, excludes logic); energy +13% (+~6% more in saturation), CACTI 6 + ORION 2 model (§5.5); no synthesized area or timing | TBD (our synthesis) |

Takeaways: neither paper reports synthesized area or critical path, so our
synthesis is a new data point. GSF routers are also free of per-flow state;
the difference is that GSF carries only ⌈log2 W⌉ frame bits per flit but needs
source queues and a barrier network, while WVC carries a full W-bit stamp per
flit. Both papers bound their counters with a chip-wide synchronized event,
which WVC also needs.
