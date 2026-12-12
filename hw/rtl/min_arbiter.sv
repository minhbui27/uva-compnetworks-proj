// Smallest-key arbiter for ONE router output port (5 inputs: N, E, S, W, L).
//
// Used for both stamp-based policies in tile.py:
//   * WVC:          key = packet stamp       (tile.py WVCArbiter)
//   * oldest-first: key = packet inject time (tile.py OldestFirstArbiter)
// The router logic is identical; only the field fed in as `key` differs.
//
// Keys are W-bit counters that wrap around. "a is earlier than b" is decided
// with modular (serial-number) arithmetic: a - b is negative as a W-bit
// two's-complement number. This is correct as long as any two competing keys
// are less than 2^(W-1) apart.
//
// Ties (equal keys) go to the lower input index. NOTE: tile.py breaks ties by
// inject_cycle and then pid instead; the two only differ on exactly equal keys.
//
// Needs min_node.sv. Purely combinational and stateless: a 3-level tournament of comparators,
//   level 1: (0 vs 1), (2 vs 3)
//   level 2: winner01 vs winner23
//   level 3: winner0123 vs 4
// Each node keeps the left (lower-index) side unless the right side is valid
// and strictly earlier, which gives the lowest-index tie-break for free.

module min_arbiter #(
    parameter int W = 16
) (
    input  logic [4:0]     req,    // req[i] = head of input FIFO i wants this output
    input  logic [5*W-1:0] key,    // key of input i is key[i*W +: W]
    input  logic           ready,  // downstream can accept a packet this cycle
    output logic [4:0]     gnt     // one-hot grant, all zero when nothing is granted
);
    logic          v01, v23, v03, vall;
    logic [W-1:0]  k01, k23, k03;
    /* verilator lint_off UNUSEDSIGNAL */
    logic [W-1:0]  kall;            // winning key (not needed by the grant)
    /* verilator lint_on UNUSEDSIGNAL */
    logic [2:0]    i01, i23, i03, iall;

    min_node #(.W(W)) n01 (
        .va(req[0]), .ka(key[0*W +: W]), .ia(3'd0),
        .vb(req[1]), .kb(key[1*W +: W]), .ib(3'd1),
        .vo(v01), .ko(k01), .io(i01));
    min_node #(.W(W)) n23 (
        .va(req[2]), .ka(key[2*W +: W]), .ia(3'd2),
        .vb(req[3]), .kb(key[3*W +: W]), .ib(3'd3),
        .vo(v23), .ko(k23), .io(i23));
    min_node #(.W(W)) n03 (
        .va(v01), .ka(k01), .ia(i01),
        .vb(v23), .kb(k23), .ib(i23),
        .vo(v03), .ko(k03), .io(i03));
    min_node #(.W(W)) nall (
        .va(v03), .ka(k03), .ia(i03),
        .vb(req[4]), .kb(key[4*W +: W]), .ib(3'd4),
        .vo(vall), .ko(kall), .io(iall));

    always_comb begin
        gnt = '0;
        if (vall && ready) gnt[iall] = 1'b1;
    end
endmodule

