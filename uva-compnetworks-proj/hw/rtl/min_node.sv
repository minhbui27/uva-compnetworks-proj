// One comparator node: pass on the earlier of two (valid, key, index) entries.
module min_node #(
    parameter int W = 16
) (
    input  logic         va, vb,
    input  logic [W-1:0] ka, kb,
    input  logic [2:0]   ia, ib,
    output logic         vo,
    output logic [W-1:0] ko,
    output logic [2:0]   io
);
    logic [W-1:0] diff;
    logic         pick_b;

    assign diff   = kb - ka;                       // modulo 2^W
    assign pick_b = vb && (!va || diff[W-1]);      // b valid and strictly earlier
    assign vo     = va | vb;
    assign ko     = pick_b ? kb : ka;
    assign io     = pick_b ? ib : ia;
endmodule
