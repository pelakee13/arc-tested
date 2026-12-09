#!/usr/bin/env python3
"""Mission 11 Stage 2 (v3, Mission 21 final gate): scan backward for
plain USDC transfer() txs until 80 new ones are found (plus the 20
from Mission 10 = 100 total), then fetch receipts, block headers,
and state checks.
- Starts from the FIXED research block 35290820, never from the
  latest block, so re-running reproduces the same 80 transfers.
- M10 hashes read from the Mission 10 CSV, never typed by hand.
- Found hashes persisted incrementally to scan-found-v3.json.
- Every batch re-fetches missing items individually with retries.
- Full log to scan-arc-100-v3.log.
- Paths resolve relative to this script; no absolute paths.
 - The original data file arc-usdc-transfers-100.csv is never
  overwritten: a re-run writes arc-usdc-transfers-100-recollected.csv
  instead.
"""
import json, subprocess, statistics, csv, sys, time, os
from collections import Counter

RPC = "https://rpc.mainnet.arc.io"
USDC = "0x3600000000000000000000000000000000000000"
TRANSFER_TOPIC = "0xddf252ad1be2c89b69c2b068fc378daa952ba7f163c4a11628f55a4df523b3ef"
DIR = os.path.dirname(os.path.abspath(__file__))
LOG = open(os.path.join(DIR, "scan-arc-100-v3.log"), "w")

def log(*a):
    print(*a, flush=True)
    print(*a, file=LOG, flush=True)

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

def chunked_robust(calls, n=20, tries=3):
    """Fetch in chunks; re-fetch any missing item individually."""
    out = [None] * len(calls)
    for i in range(0, len(calls), n):
        chunk = calls[i:i+n]
        res = batch(chunk)
        for j, r in enumerate(res):
            out[i+j] = r
    for attempt in range(tries):
        missing = [i for i, r in enumerate(out) if r is None]
        if not missing:
            break
        log(f"re-fetching {len(missing)} missing items, attempt {attempt+1}")
        for i in missing:
            r = batch([calls[i]])
            out[i] = r[0] if r else None
    return out

t0 = time.time()
START_BLOCK = 35290820  # fixed research block; never the latest block
log(f"start block {START_BLOCK} (fixed), chainId {int(batch([('eth_chainId', [])])[0], 16)}")

# Mission 10 hashes, from the real CSV
M10 = [r["tx_hash"] for r in csv.DictReader(open(os.path.join(DIR, "arc-usdc-transfers-2026-12-08.csv")))]
log(f"Mission 10 hashes from CSV: {len(M10)}")

FOUND_FILE = os.path.join(DIR, "scan-found-v3.json")
found = {}
if os.path.exists(FOUND_FILE):
    found = json.load(open(FOUND_FILE))
    log(f"resumed with {len(found)} previously found hashes")
TARGET_NEW = 80
SLICE = 500
MAX_BLOCKS = 90000
end = START_BLOCK
while len(found) < TARGET_NEW and START_BLOCK - end < MAX_BLOCKS:
    frm, to = end - SLICE + 1, end
    logs = batch([("eth_getLogs", [{"fromBlock": hex(frm), "toBlock": hex(to),
                                     "address": USDC, "topics": [TRANSFER_TOPIC]}])])[0]
    cnt = Counter(l["transactionHash"] for l in logs)
    cands = [h for h, c in cnt.items() if c == 1 and h not in found and h not in M10]
    if cands:
        txs = chunked_robust([("eth_getTransactionByHash", [h]) for h in cands])
        for h, tx in zip(cands, txs):
            if tx and tx.get("input", "").startswith("0xa9059cbb") and tx.get("to", "").lower() == USDC.lower():
                found[h] = f"scan_{frm}_{to}"
                json.dump(found, open(FOUND_FILE, "w"))
                if len(found) >= TARGET_NEW:
                    break
    end = frm - 1
    if (START_BLOCK - end) % 4000 < SLICE:
        log(f"scanned {START_BLOCK - end} blocks, found {len(found)} new, {time.time()-t0:.0f}s")
log(f"scan done: {len(found)} new plain transfers over {START_BLOCK - end} blocks in {time.time()-t0:.0f}s")

all_hashes = M10 + list(found.keys())
log(f"total sample: {len(all_hashes)} (20 Mission 10 + {len(found)} new)")

txs = chunked_robust([("eth_getTransactionByHash", [h]) for h in all_hashes])
rcs = chunked_robust([("eth_getTransactionReceipt", [h]) for h in all_hashes])
log(f"txs ok: {sum(1 for t in txs if t)}/{len(txs)}, receipts ok: {sum(1 for r in rcs if r)}/{len(rcs)}")
blocks_needed = sorted({int(rc["blockNumber"], 16) for rc in rcs if rc})
hdrs = chunked_robust([("eth_getBlockByNumber", [hex(b), False]) for b in blocks_needed])
hdr_by_num = {b: h for b, h in zip(blocks_needed, hdrs) if h}

def bal_call(addr, blk):
    data = "0x70a08231" + "000000000000000000000000" + addr[2:].lower()
    return ("eth_call", [{"to": USDC, "data": data}, hex(blk)])

state_calls, meta = [], []
skipped = []
for h, tx, rc in zip(all_hashes, txs, rcs):
    if not tx or not rc or rc.get("status") != "0x1":
        skipped.append(h)
        continue
    bnum = int(rc["blockNumber"], 16)
    to = "0x" + tx["input"][10:74][-40:]
    frm = tx["from"]
    state_calls.append(bal_call(to, bnum - 1))
    state_calls.append(bal_call(frm, bnum - 1))
    state_calls.append(bal_call(frm, bnum))
    state_calls.append(("eth_getCode", [to, hex(bnum)]))
    meta.append((h, tx, rc, bnum, to, frm))
log(f"skipped in phase B: {len(skipped)}")

state = chunked_robust(state_calls)
log(f"state calls ok: {sum(1 for s in state if s is not None)}/{len(state)}")
rows = []
for i, (h, tx, rc, bnum, to, frm) in enumerate(meta):
    vals = state[i*4:i*4+4]
    if any(v is None for v in vals):
        log("SKIP state-missing", h[:12])
        continue
    rbal_before = int(vals[0], 16) / 1e6
    sbal_before = int(vals[1], 16) / 1e6
    sbal_after = int(vals[2], 16) / 1e6
    code = vals[3]
    is_contract = code not in ("0x", "0x0", None) and len(code) > 4
    gas = int(rc["gasUsed"], 16)
    eff = int(rc["effectiveGasPrice"], 16)
    base = int(hdr_by_num[bnum]["baseFeePerGas"], 16)
    ts = int(hdr_by_num[bnum]["timestamp"], 16)
    prio = eff - base
    amount = int(tx["input"][74:138], 16) / 1e6
    rows.append({
        "hash": h, "block": bnum, "timestamp": ts, "from": frm, "to": to,
        "amount_usdc": amount, "gas_used": gas,
        "gas_price_gwei": eff / 1e9, "base_fee_gwei": base / 1e9,
        "priority_fee_gwei": prio / 1e9, "fee_usdc": gas * eff / 1e18,
        "base_fee_usdc": gas * base / 1e18, "priority_fee_usdc": gas * prio / 1e18,
        "status": "Success",
        "recipient_balance_before_usdc": rbal_before,
        "sender_balance_before_usdc": sbal_before,
        "sender_balance_after_usdc": sbal_after,
        "recipient_is_contract": is_contract,
    })

out_csv = os.path.join(DIR, "arc-usdc-transfers-100-recollected.csv")
fields = ["hash","block","timestamp","from","to","amount_usdc","gas_used",
          "gas_price_gwei","base_fee_gwei","priority_fee_gwei","fee_usdc",
          "base_fee_usdc","priority_fee_usdc","status",
          "recipient_balance_before_usdc","sender_balance_before_usdc",
          "sender_balance_after_usdc","recipient_is_contract"]
with open(out_csv, "w", newline="") as f:
    w = csv.DictWriter(f, fieldnames=fields)
    w.writeheader()
    for r in rows:
        w.writerow(r)
log(f"wrote {out_csv} ({len(rows)} rows) in {time.time()-t0:.0f}s total")

fees = [r["fee_usdc"] for r in rows]
gases = [r["gas_used"] for r in rows]
log(f"N={len(rows)} fee min {min(fees):.8f} max {max(fees):.8f} mean {statistics.mean(fees):.8f} median {statistics.median(fees):.8f}")
log(f"gas min {min(gases)} max {max(gases)} mean {statistics.mean(gases):.0f} median {statistics.median(gases)}")
log(f"base fee total mean {statistics.mean([r['base_fee_usdc'] for r in rows]):.8f} median {statistics.median([r['base_fee_usdc'] for r in rows]):.8f}")
log(f"priority fee total mean {statistics.mean([r['priority_fee_usdc'] for r in rows]):.8f} median {statistics.median([r['priority_fee_usdc'] for r in rows]):.8f}")
log(f"priority share mean {statistics.mean([r['priority_fee_usdc']/r['fee_usdc'] for r in rows])*100:.1f}%")
lo = [r for r in rows if r["gas_used"] < 60000]
hi = [r for r in rows if r["gas_used"] >= 60000]
log(f"LOW cluster n={len(lo)} gas {min([r['gas_used'] for r in lo]) if lo else 0}-{max([r['gas_used'] for r in lo]) if lo else 0}")
log(f"HIGH cluster n={len(hi)} gas {min([r['gas_used'] for r in hi]) if hi else 0}-{max([r['gas_used'] for r in hi]) if hi else 0}")
for label, grp in [("LOW", lo), ("HIGH", hi)]:
    if not grp:
        continue
    log(f"{label}: new-recipient {sum(1 for r in grp if r['recipient_balance_before_usdc']==0)}/{len(grp)}, contract-recipient {sum(1 for r in grp if r['recipient_is_contract'])}/{len(grp)}, sender-emptied {sum(1 for r in grp if r['sender_balance_after_usdc']==0)}/{len(grp)}")
log(f"gas price {min([r['gas_price_gwei'] for r in rows]):.3f}-{max([r['gas_price_gwei'] for r in rows]):.3f} Gwei; base fee {min([r['base_fee_gwei'] for r in rows]):.3f}-{max([r['base_fee_gwei'] for r in rows]):.3f} Gwei")
log(f"timestamps {min([r['timestamp'] for r in rows])} to {max([r['timestamp'] for r in rows])}")
LOG.close()
