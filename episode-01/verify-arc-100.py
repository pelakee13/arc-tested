#!/usr/bin/env python3
"""Re-verify the 100 Arc USDC transfers in arc-usdc-transfers-100.csv
by their recorded hashes. Read-only; no wallet, no key, no signing.
- Every block, balance, and fee is re-read from the CSV hashes, never
  from the latest block, so the check is deterministic.
- Paths resolve relative to this script; pass a CSV path to check a
  copy elsewhere.
Usage: python3 verify-arc-100.py [path/to/arc-usdc-transfers-100.csv]
Exit code 0 when every transfer matches, 1 when any transfer
mismatches or is missing.
"""
import csv, json, os, subprocess, sys

HERE = os.path.dirname(os.path.abspath(__file__))
CSV = sys.argv[1] if len(sys.argv) > 1 else os.path.join(HERE, "arc-usdc-transfers-100.csv")
RPC = "https://rpc.mainnet.arc.io"
USDC = "0x3600000000000000000000000000000000000000"

def batch(calls):
    body = json.dumps([{"jsonrpc": "2.0", "id": i, "method": m, "params": p}
                       for i, (m, p) in enumerate(calls)])
    cp = subprocess.run(["curl", "-s", "-m", "90", "--retry", "1", "-X", "POST", RPC,
                         "-H", "Content-Type: application/json",
                         "-H", "User-Agent: curl/8.0", "-d", "@-"],
                        input=body.encode(), capture_output=True, timeout=120)
    out = json.loads(cp.stdout.decode())
    if isinstance(out, dict):
        out = [out]
    res = [None] * len(calls)
    for item in out:
        if "result" in item:
            res[item["id"]] = item["result"]
    return res

def chunked(calls, n=20):
    out = []
    for i in range(0, len(calls), n):
        out.extend(batch(calls[i:i+n]))
    return out

def bal_call(addr, blk):
    data = "0x70a08231" + "000000000000000000000000" + addr[2:].lower()
    return ("eth_call", [{"to": USDC, "data": data}, hex(blk)])

def close(a, b, eps=1e-9):
    return abs(a - b) <= eps

rows = list(csv.DictReader(open(CSV)))
assert len(rows) == 100, f"expected 100 rows, got {len(rows)}"
hashes = [r["hash"] for r in rows]
txs = chunked([("eth_getTransactionByHash", [h]) for h in hashes])
rcs = chunked([("eth_getTransactionReceipt", [h]) for h in hashes])
blocks = sorted({int(r["block"]) for r in rows})
hdrs = chunked([("eth_getBlockByNumber", [hex(b), False]) for b in blocks])
hdr = {b: h for b, h in zip(blocks, hdrs)}

state_calls = []
for r in rows:
    bnum = int(r["block"])
    state_calls.append(bal_call(r["to"], bnum - 1))
    state_calls.append(bal_call(r["from"], bnum - 1))
    state_calls.append(bal_call(r["from"], bnum))
    state_calls.append(("eth_getCode", [r["to"], hex(bnum)]))
state = chunked(state_calls)

bad = 0
for i, r in enumerate(rows):
    tx, rc = txs[i], rcs[i]
    bnum = int(r["block"])
    errs = []
    if not tx or not rc:
        print(f"MISSING {r['hash'][:12]}")
        bad += 1
        continue
    if int(rc["blockNumber"], 16) != bnum:
        errs.append("block")
    if int(rc["status"], 16) != 1:
        errs.append("status")
    if int(rc["gasUsed"], 16) != int(r["gas_used"]):
        errs.append("gas_used")
    eff = int(rc["effectiveGasPrice"], 16)
    base = int(hdr[bnum]["baseFeePerGas"], 16)
    gas = int(rc["gasUsed"], 16)
    if not close(gas * eff / 1e18, float(r["fee_usdc"])):
        errs.append("fee_usdc")
    if not close(gas * base / 1e18, float(r["base_fee_usdc"])):
        errs.append("base_fee_usdc")
    if not close(gas * (eff - base) / 1e18, float(r["priority_fee_usdc"])):
        errs.append("priority_fee_usdc")
    if int(tx["input"][74:138], 16) / 1e6 != float(r["amount_usdc"]):
        errs.append("amount_usdc")
    vals = state[i*4:i*4+4]
    if any(v is None for v in vals):
        errs.append("state-missing")
    else:
        if int(vals[0], 16) / 1e6 != float(r["recipient_balance_before_usdc"]):
            errs.append("recipient_balance_before")
        if int(vals[1], 16) / 1e6 != float(r["sender_balance_before_usdc"]):
            errs.append("sender_balance_before")
        if int(vals[2], 16) / 1e6 != float(r["sender_balance_after_usdc"]):
            errs.append("sender_balance_after")
        code = vals[3]
        is_contract = code not in ("0x", "0x0", None) and len(code) > 4
        if str(is_contract) != r["recipient_is_contract"]:
            errs.append("recipient_is_contract")
    if errs:
        bad += 1
        print(f"MISMATCH {r['hash'][:12]}: {', '.join(errs)}")
print(f"checked {len(rows)} transfers by hash: {len(rows) - bad} match, {bad} mismatch")
sys.exit(1 if bad else 0)
