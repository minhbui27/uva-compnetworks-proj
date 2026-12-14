// Weighted-virtual-clock stamper for ONE network interface.
//
// Mirrors tile.py VirtualClockStamper with scope="slice" (one clock per NI,
// which is what a single NI can implement on its own):
//
//     VC <- max(now, VC) + incr          stamp = new VC
//
// Units: like tile.py, time is counted in 1/S cycle, so `now` advances by
// NOW_STEP (= S) every cycle and `incr` = C * S / w is an integer. `incr`
// is an input so software (the hypervisor) can program each tenant's weight.
//
// The NI drives `fire` high in the cycle a packet enters the router; that
// packet must carry `stamp` from the same cycle. VC updates at the clock edge.
//
// `max` is modular (wrap-around) like min_arbiter: correct while VC and now
// are less than 2^(W-1) apart. A saturated tenant's VC runs ahead of `now`
// without bound, so a real design needs either W large enough for the run
// or a periodic reset. `clear` provides that reset: it sets VC to now
// (forgets the tenant's history), e.g. once per frame as PVC does.

module vc_stamper #(
    parameter int W        = 32,
    parameter int NOW_STEP = 1
) (
    input  logic         clk,
    input  logic         rst,     // synchronous, active high: now = 0, VC = 0
    input  logic [W-1:0] incr,    // C * S / w for this NI's tenant
    input  logic         fire,    // a packet is injected this cycle
    input  logic         clear,   // optional frame reset: VC <- now
    output logic [W-1:0] stamp,   // stamp for a packet injected this cycle
    output logic [W-1:0] now      // exposed for debug / testbench
);
    logic [W-1:0] vc;
    logic [W-1:0] lead;           // vc - now (modulo 2^W)
    logic [W-1:0] base;

    assign lead  = vc - now;
    assign base  = lead[W-1] ? now : vc;           // vc earlier than now -> use now
    assign stamp = base + incr;

    always_ff @(posedge clk) begin
        if (rst) begin
            now <= '0;
            vc  <= '0;
        end else begin
            now <= now + W'(NOW_STEP);
            if (fire)
                vc <= stamp;
            else if (clear)
                vc <= now;
        end
    end
endmodule
