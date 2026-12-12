"""Two sources compete for shared links on a 4 x 4 mesh (round-robin)."""

from collections import Counter

from tile import Mesh, TrafficEvent


def main():
    mapping = {("A", 0): (0, 0), ("A", 1): (0, 1), ("A", 2): (3, 3)}
    traffic = {
        mapping[("A", rank)]: [TrafficEvent(cycle, "A", rank, 2) for cycle in range(20)]
        for rank in (0, 1)
    }
    mesh = Mesh(4, 4, mapping, traffic, fifo_depth=1)
    mesh.run(120)
    received = mesh.stats.delivered
    for packet, arrival in received:
        print(f"Packet {packet.pid:2}: {packet.src} -> {packet.dst}; "
              f"generated {packet.gen_cycle:2}, injected {packet.inject_cycle:2}, "
              f"arrived {arrival:2}")
    totals = Counter(packet.src for packet, _ in received)
    if len(received) != 40 or len({packet.pid for packet, _ in received}) != 40:
        raise RuntimeError("Expected 40 distinct delivered packets")
    if totals != Counter({(0, 0): 20, (0, 1): 20}):
        raise RuntimeError("Unexpected delivery count per source")
    print(f"\nDelivered {len(received)}/40 packets: {dict(totals)}")


if __name__ == "__main__":
    main()
