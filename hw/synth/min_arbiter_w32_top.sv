// Self-contained synthesis file: every module needed is in this file and
// all widths are hardcoded (no parameters). Generated from hw/rtl/*.sv;
// functionally identical, checked by hw/run_tests.py (tb/test_tops.py).
//   SCLK : clock      RST : synchronous, active-high reset
// Inputs and outputs are registered (2-cycle latency) so the timing report
// is flop -> logic -> flop.
/* verilator lint_off DECLFILENAME */
// Top module: min_arbiter_w32_top  (WVC router arbiter, 32-bit stamps)

module min_node_w32 (
    input  logic        va, vb,
    input  logic [31:0] ka, kb,
    input  logic [2:0]  ia, ib,
    output logic        vo,
    output logic [31:0] ko,
    output logic [2:0]  io
);
    /* verilator lint_off UNUSEDSIGNAL */
    logic [31:0] diff;  // only the sign bit is used
    /* verilator lint_on UNUSEDSIGNAL */
    logic        pick_b;
    assign diff   = kb - ka;                       // modulo 2^32
    assign pick_b = vb && (!va || diff[31]);       // b valid and strictly earlier
    assign vo     = va | vb;
    assign ko     = pick_b ? kb : ka;
    assign io     = pick_b ? ib : ia;
endmodule

module min_arbiter_w32 (
    input  logic [4:0]  req,
    input  logic [159:0] key,      // key of input i is key[i*32 +: 32]
    input  logic        ready,
    output logic [4:0]  gnt
);
    logic        v01, v23, v03, vall;
    logic [31:0] k01, k23, k03;
    /* verilator lint_off UNUSEDSIGNAL */
    logic [31:0] kall;          // winning key, not needed for the grant
    /* verilator lint_on UNUSEDSIGNAL */
    logic [2:0]  i01, i23, i03, iall;

    min_node_w32 n01 (.va(req[0]), .ka(key[31:0]),   .ia(3'd0),
                    .vb(req[1]), .kb(key[63:32]),  .ib(3'd1),
                    .vo(v01), .ko(k01), .io(i01));
    min_node_w32 n23 (.va(req[2]), .ka(key[95:64]), .ia(3'd2),
                    .vb(req[3]), .kb(key[127:96]), .ib(3'd3),
                    .vo(v23), .ko(k23), .io(i23));
    min_node_w32 n03 (.va(v01), .ka(k01), .ia(i01),
                    .vb(v23), .kb(k23), .ib(i23),
                    .vo(v03), .ko(k03), .io(i03));
    min_node_w32 nall (.va(v03), .ka(k03), .ia(i03),
                     .vb(req[4]), .kb(key[159:128]), .ib(3'd4),
                     .vo(vall), .ko(kall), .io(iall));

    always_comb begin
        gnt = 5'b0;
        if (vall && ready) gnt[iall] = 1'b1;
    end
endmodule

module min_arbiter_w32_top (
    input  logic        SCLK,
    input  logic        RST,
    input  logic [4:0]  req,
    input  logic [159:0] key,
    input  logic        ready,
    output logic [4:0]  gnt
);
    logic [4:0]  req_q;
    logic [159:0] key_q;
    logic        ready_q;
    logic [4:0]  gnt_d;

    min_arbiter_w32 u_arb (.req(req_q), .key(key_q), .ready(ready_q), .gnt(gnt_d));

    always_ff @(posedge SCLK) begin
        if (RST) begin
            req_q <= 5'b0;  key_q <= 160'b0;  ready_q <= 1'b0;  gnt <= 5'b0;
        end else begin
            req_q <= req;   key_q <= key;   ready_q <= ready;   gnt <= gnt_d;
        end
    end
endmodule
