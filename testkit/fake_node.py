#!/usr/bin/env python3
"""
Minimal fake bitcoind JSON-RPC serving a synthetic chain (from CHAIN_DIR/blocks),
so the checks that need a node can run without one.

    python3 fake_node.py CHAIN_DIR [--port 18443]     (writes CHAIN_DIR/fake_datadir/.cookie)

Supports: getblockcount, getblockhash, getblockheader, getblock <hash> 2 (vout values and scripts, vin, sizes and fees).
"""
import argparse, glob, http.server, json, os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import blockgen as bg

def main():
    ap = argparse.ArgumentParser(); ap.add_argument("chain_dir"); ap.add_argument("--port", type=int, default=18443)
    a = ap.parse_args()
    blocks_dir = os.path.join(a.chain_dir, "blocks")
    exp = bg.expected_results(blocks_dir, confirmations=0)
    raw = {bg.display_hash(r[:80]): r for f in sorted(glob.glob(os.path.join(blocks_dir, "blk*.dat"))) for r in bg.read_blk(f)}
    chain = exp["main_chain"]
    def block_json(h):
        r = raw[h]; t = int.from_bytes(r[68:72], "little")
        txs = [{"vin": [{}] * len(inputs),
                "vout": [{"value": amount / 1e8, "scriptPubKey": {"hex": "51"}} for amount in outputs]}
               for _, inputs, outputs, _ in bg.transactions(r)]
        for tx, (fee, size) in zip(txs[1:], bg.tx_fees(r)):
            tx.update(fee=fee / 1e8, vsize=size)
        return {"hash": h, "time": t, "tx": txs}
    def result(m, p):
        if m == "getblockcount": return len(chain) - 1
        if m == "getblockhash": return chain[p[0]]
        if m == "getblockheader": return {"time": int.from_bytes(raw[p[0]][68:72], "little")}
        if m == "getblock": return block_json(p[0])
        raise ValueError(m)
    class H(http.server.BaseHTTPRequestHandler):
        def log_message(self, *x): pass
        def do_POST(self):
            body = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
            items = body if isinstance(body, list) else [body]
            out = [{"id": i["id"], "result": result(i["method"], i.get("params", [])), "error": None} for i in items]
            data = json.dumps(out if isinstance(body, list) else out[0]).encode()
            self.send_response(200); self.end_headers(); self.wfile.write(data)
    dd = os.path.join(a.chain_dir, "fake_datadir"); os.makedirs(dd, exist_ok=True)
    open(os.path.join(dd, ".cookie"), "w").write("test:test")
    print(f"fake node on 127.0.0.1:{a.port}, {len(chain)} blocks; datadir {dd}", flush=True)
    http.server.HTTPServer(("127.0.0.1", a.port), H).serve_forever()

if __name__ == "__main__":
    main()
