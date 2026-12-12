// Synthesis wrapper for min_arbiter (WVC / oldest-first router arbiter).
//
// min_arbiter is purely combinational; this wrapper registers every input
// and output so synthesis sees a flop -> arbiter -> flop path (clean timing
// report, comparable with rr_arbiter_top).
//   SCLK : clock
//   RST  : synchronous, active-high reset (clears all wrapper registers)
// Latency: inputs applied in cycle c appear on gnt in cycle c + 2.
// Needs min_arbiter.sv and min_node.sv.

module min_arbiter_top #(
    parameter int W = 16
) (
    input  logic           SCLK,
    input  logic           RST,
    input  logic [4:0]     req,
    input  logic [5*W-1:0] key,
    input  logic           ready,
    output logic [4:0]     gnt
);
    logic [4:0]     req_q;
    logic [5*W-1:0] key_q;
    logic           ready_q;
    logic [4:0]     gnt_d;

    min_arbiter #(.W(W)) u_arb (
        .req(req_q), .key(key_q), .ready(ready_q), .gnt(gnt_d));

    always_ff @(posedge SCLK) begin
        if (RST) begin
            req_q   <= '0;
            key_q   <= '0;
            ready_q <= 1'b0;
            gnt     <= '0;
        end else begin
            req_q   <= req;
            key_q   <= key;
            ready_q <= ready;
            gnt     <= gnt_d;
        end
    end
endmodule
