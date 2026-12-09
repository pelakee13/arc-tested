#!/usr/bin/env python3
"""Verify the same-block prior-receipt check for Mission 18.

For each of the 13 low-cluster zero-balance transfers in
arc-usdc-transfers-100.csv, check whether any USDC Transfer log to the
same recipient exists earlier in the same block (lower transaction
index than the transfer itself). Uses the docs RPC with a curl
User-Agent (urllib's default UA gets 403 on this endpoint).
"""
import csv, json, os, subprocess, sys

RPC = "https://rpc.mainnet.arc.io"
USDC = "0x3600000000000000000000000000000000000000"
TRANSFER_TOPIC = "0xddf252ad1be2c89b69c2b068fc378daa952ba7f163c4a11628f55a4df523b3ef"
CSV = os.path.join(os.path.dirname(os.path.abspath(__file__)), "arc-usdc-transfers-100.csv")

def rpc(method, params):
    payload = json.dumps({"jsonrpc": "2.0", "id": 1, "method": method, "params": params})
    out = subprocess.run(
        ["curl", "-s", "-A", "curl/8.0", "-H", "Content-Type: application/json",
         "-d", payload, RPC],
        capture_output=True, text=True, timeout=30)
    data = json.loads(out.stdout)
    if "error" in data:
        raise RuntimeError(f"{method} {data['error']}")
    return data["result"]

rows = list(csv.DictReader(open(CSV)))
low_zero = [r for r in rows
            if float(r["recipient_balance_before_usdc"]) == 0
            and int(r["gas_used"]) < 50000]
print(f"low-cluster zero-balance transfers: {len(low_zero)}")
assert len(low_zero) == 13, "expected 13 exceptions"

found = 0
for r in low_zero:
    blk = int(r["block"])
    h = r["hash"]
    # our transaction index in its block
    rc = rpc("eth_getTransactionReceipt", [h])
    tx_idx = int(rc["transactionIndex"], 16)
    to = r["to"].lower()
    padded = "0x000000000000000000000000" + to[2:]
    logs = rpc("eth_getLogs", [{
        "fromBlock": hex(blk), "toBlock": hex(blk),
        "address": USDC,
        "topics": [TRANSFER_TOPIC, None, padded]}])
    earlier = [l for l in logs if int(l["transactionIndex"], 16) < tx_idx]
    print(f"{h[:12]} block {blk} txIdx {tx_idx} "
          f"logs-to-recipient {len(logs)} earlier {len(earlier)}")
    if earlier:
        found += 1
print(f"transfers with a prior same-block receipt: {found} of {len(low_zero)}")
