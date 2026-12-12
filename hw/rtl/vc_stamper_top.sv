// Synthesis wrapper for vc_stamper (WVC network-interface stamper).
//
//   SCLK : clock
//   RST  : synchronous, active-high reset (wrapper registers, now, VC)
// Inputs are registered, then fed to the stamper; the stamp output is
// registered. A fire applied in cycle c (counting from the first cycle
// after reset) is seen by the stamper in cycle c + 1, so its stamp uses
// now = (c + 1) * NOW_STEP, and it appears on `stamp` in cycle c + 2.
// `incr` stays a primary input (programmed per tenant), so synthesis keeps
// the adder. Needs vc_stamper.sv.

module vc_stamper_top #(
    parameter int W        = 32,
    parameter int NOW_STEP = 96
) (
    input  logic         SCLK,
    input  logic         RST,
    input  logic [W-1:0] incr,
    input  logic         fire,
    input  logic         clear,
    output logic [W-1:0] stamp
);
    logic [W-1:0] incr_q;
    logic         fire_q, clear_q;
    logic [W-1:0] stamp_d;
    /* verilator lint_off UNUSEDSIGNAL */
    logic [W-1:0] now_unused;
    /* verilator lint_on UNUSEDSIGNAL */

    vc_stamper #(.W(W), .NOW_STEP(NOW_STEP)) u_stamp (
        .clk(SCLK), .rst(RST), .incr(incr_q), .fire(fire_q), .clear(clear_q),
        .stamp(stamp_d), .now(now_unused));

    always_ff @(posedge SCLK) begin
        if (RST) begin
            incr_q  <= '0;
            fire_q  <= 1'b0;
            clear_q <= 1'b0;
            stamp   <= '0;
        end else begin
            incr_q  <= incr;
            fire_q  <= fire;
            clear_q <= clear;
            stamp   <= stamp_d;
        end
    end
endmodule
