// Self-contained synthesis file: every module needed is in this file and
// all widths are hardcoded (no parameters). Generated from hw/rtl/*.sv;
// functionally identical, checked by hw/run_tests.py (tb/test_tops.py).
//   SCLK : clock      RST : synchronous, active-high reset
// Inputs and outputs are registered (2-cycle latency) so the timing report
// is flop -> logic -> flop.
/* verilator lint_off DECLFILENAME */
// Top module: vc_stamper_top  (WVC network-interface stamper, 32-bit,
// now advances by 96 per cycle = lcm of tenant weights 4/12/16/32)

module vc_stamper_w32 (
    input  logic        clk,
    input  logic        rst,
    input  logic [31:0] incr,
    input  logic        fire,
    input  logic        clear,
    output logic [31:0] stamp
);
    logic [31:0] now, vc, base;
    /* verilator lint_off UNUSEDSIGNAL */
    logic [31:0] lead;                               // only the sign bit is used
    /* verilator lint_on UNUSEDSIGNAL */

    assign lead  = vc - now;
    assign base  = lead[31] ? now : vc;              // max(now, vc), modulo 2^32
    assign stamp = base + incr;

    always_ff @(posedge clk) begin
        if (rst) begin
            now <= 32'd0;
            vc  <= 32'd0;
        end else begin
            now <= now + 32'd96;
            if (fire)       vc <= stamp;
            else if (clear) vc <= now;
        end
    end
endmodule

module vc_stamper_top (
    input  logic        SCLK,
    input  logic        RST,
    input  logic [31:0] incr,
    input  logic        fire,
    input  logic        clear,
    output logic [31:0] stamp
);
    logic [31:0] incr_q, stamp_d;
    logic        fire_q, clear_q;

    vc_stamper_w32 u_stamp (.clk(SCLK), .rst(RST), .incr(incr_q), .fire(fire_q),
                            .clear(clear_q), .stamp(stamp_d));

    always_ff @(posedge SCLK) begin
        if (RST) begin
            incr_q <= 32'd0;  fire_q <= 1'b0;  clear_q <= 1'b0;  stamp <= 32'd0;
        end else begin
            incr_q <= incr;   fire_q <= fire;  clear_q <= clear;  stamp <= stamp_d;
        end
    end
endmodule
