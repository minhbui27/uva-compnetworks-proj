// Round-robin arbiter for ONE router output port.
//
// Mirrors tile.py RoundRobinArbiter:
//   * choose : grant the first requester at or after the pointer (wrapping),
//   * granted: move the pointer to the input just after the winner,
//              and only when a grant actually happens.
// Input order follows tile.PORTS: 0 = N, 1 = E, 2 = S, 3 = W, 4 = L.
//
// `ready` is the start-of-cycle credit check (downstream FIFO / NI has space).
// When ready is low, nothing is granted and the pointer does not move.
// The grant is combinational (decide phase); the pointer updates on the clock
// edge (commit phase).
//
// Implementation: the standard masked priority arbiter.
//   masked = requests at or after the pointer
//   if any: grant the lowest-index one of those, else the lowest-index request
//   (that is the wrap-around).
// "Lowest set bit" is x & -x (two's complement), a short carry chain.

module rr_arbiter #(
    parameter int N = 5
) (
    input  logic         clk,
    input  logic         rst,     // synchronous, active high
    input  logic [N-1:0] req,     // req[i] = head of input FIFO i wants this output
    input  logic         ready,   // downstream can accept a packet this cycle
    output logic [N-1:0] gnt      // one-hot grant, all zero when nothing is granted
);
    localparam int PW = (N > 1) ? $clog2(N) : 1;

    logic [PW-1:0] ptr;           // input that gets first chance next time
    logic [N-1:0]  mask;          // mask[i] = 1 for inputs i >= ptr
    logic [N-1:0]  masked;        // requests at or after the pointer
    logic [N-1:0]  sel;           // the set we pick from
    logic [N-1:0]  pick;          // lowest set bit of sel (one-hot or zero)

    always_comb begin
        for (int i = 0; i < N; i++)
            mask[i] = (i >= int'(ptr));
        masked = req & mask;
        sel    = (masked != '0) ? masked : req;
        pick   = sel & (~sel + 1'b1);
        gnt    = ready ? pick : '0;
    end

    // Pointer <- (winner + 1) mod N, only on a real grant.
    always_ff @(posedge clk) begin
        if (rst)
            ptr <= '0;
        else if (gnt != '0) begin
            for (int i = 0; i < N; i++)
                if (gnt[i])
                    ptr <= (i == N - 1) ? '0 : PW'(i + 1);
        end
    end
endmodule
