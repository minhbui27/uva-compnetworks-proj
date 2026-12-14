// Synthesis wrapper for rr_arbiter (round-robin baseline).
//
// Same register boundary as min_arbiter_top so the two compare fairly:
//   SCLK : clock
//   RST  : synchronous, active-high reset (wrapper registers + pointer)
// Latency: inputs applied in cycle c appear on gnt in cycle c + 2.
// Needs rr_arbiter.sv.

module rr_arbiter_top #(
    parameter int N = 5
) (
    input  logic         SCLK,
    input  logic         RST,
    input  logic [N-1:0] req,
    input  logic         ready,
    output logic [N-1:0] gnt
);
    logic [N-1:0] req_q;
    logic         ready_q;
    logic [N-1:0] gnt_d;

    rr_arbiter #(.N(N)) u_arb (
        .clk(SCLK), .rst(RST), .req(req_q), .ready(ready_q), .gnt(gnt_d));

    always_ff @(posedge SCLK) begin
        if (RST) begin
            req_q   <= '0;
            ready_q <= 1'b0;
            gnt     <= '0;
        end else begin
            req_q   <= req;
            ready_q <= ready;
            gnt     <= gnt_d;
        end
    end
endmodule
