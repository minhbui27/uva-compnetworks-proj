// Self-contained synthesis file: every module needed is in this file and
// all widths are hardcoded (no parameters). Generated from hw/rtl/*.sv;
// functionally identical, checked by hw/run_tests.py (tb/test_tops.py).
//   SCLK : clock      RST : synchronous, active-high reset
// Inputs and outputs are registered (2-cycle latency) so the timing report
// is flop -> logic -> flop.
/* verilator lint_off DECLFILENAME */
// Top module: rr_arbiter_top  (round-robin baseline, 5 inputs)

module rr_arbiter_n5 (
    input  logic       clk,
    input  logic       rst,
    input  logic [4:0] req,
    input  logic       ready,
    output logic [4:0] gnt
);
    logic [2:0] ptr;                  // input that gets first chance next time
    logic [4:0] mask, masked, sel, pick;

    always_comb begin
        mask[0] = (ptr <= 3'd0);      // mask[i] = 1 for inputs i >= ptr
        mask[1] = (ptr <= 3'd1);
        mask[2] = (ptr <= 3'd2);
        mask[3] = (ptr <= 3'd3);
        mask[4] = (ptr <= 3'd4);
        masked  = req & mask;
        sel     = (masked != 5'b0) ? masked : req;   // wrap if none at/after ptr
        pick    = sel & (~sel + 5'd1);               // lowest set bit
        gnt     = ready ? pick : 5'b0;
    end

    always_ff @(posedge clk) begin                   // ptr <- winner + 1 (mod 5)
        if (rst)         ptr <= 3'd0;
        else if (gnt[0]) ptr <= 3'd1;
        else if (gnt[1]) ptr <= 3'd2;
        else if (gnt[2]) ptr <= 3'd3;
        else if (gnt[3]) ptr <= 3'd4;
        else if (gnt[4]) ptr <= 3'd0;
    end
endmodule

module rr_arbiter_top (
    input  logic       SCLK,
    input  logic       RST,
    input  logic [4:0] req,
    input  logic       ready,
    output logic [4:0] gnt
);
    logic [4:0] req_q;
    logic       ready_q;
    logic [4:0] gnt_d;

    rr_arbiter_n5 u_arb (.clk(SCLK), .rst(RST), .req(req_q), .ready(ready_q), .gnt(gnt_d));

    always_ff @(posedge SCLK) begin
        if (RST) begin
            req_q <= 5'b0;  ready_q <= 1'b0;  gnt <= 5'b0;
        end else begin
            req_q <= req;   ready_q <= ready;   gnt <= gnt_d;
        end
    end
endmodule
