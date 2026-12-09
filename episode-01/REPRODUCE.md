# Arc, Tested Episode 01 — How to reproduce the numbers

No wallet, no API key, no account, no secret is needed. Everything is
read-only against Arc's public RPC and Explorer.

## Files

- `article.md` — final article.
- `mission11-arc-tested-ep01-v3.png` — final infographic (1200x1490).
- `arc-usdc-transfers-100.csv` — the 100 transfers (header + 100 rows).
- `arc-usdc-transfers-2026-12-08.csv` — the original 20-transfer seed
  sample the 100-transfer sample builds on.
- `scan-arc-100-v3.py` — the collection script.
- `verify-arc-100.py` — re-verifies all 100 transfers by their recorded hashes.
- `verify-same-block.py` — re-checks the 13 low-cluster zero-balance
  exceptions for a prior receipt in the same block.
- `build-m11-image-v3.py` — rebuilds the infographic from the CSV.
- `requirements.txt` — Python packages for the image script (matplotlib,
  Pillow). The script also uses the DejaVu Sans font bundled with
  matplotlib, and crops the Explorer screenshot out of
  `mission11-arc-tested-ep01.png` (the Episode 01 v2 image).

All scripts resolve paths relative to their own directory and use no
absolute paths.

## Step 1 — Re-collect the sample

```
python3 scan-arc-100-v3.py
```

It scans 58,500 blocks backward from the fixed block 35,290,820 on
https://rpc.mainnet.arc.io (never from the latest block), keeps only
successful plain transfer() calls to the native USDC token
(0x3600000000000000000000000000000000000000), and writes
`arc-usdc-transfers-100-recollected.csv`. The original
`arc-usdc-transfers-100.csv` is never overwritten. A transfer counts
only if its input starts with the transfer() selector 0xa9059cbb, it
is sent directly to the token contract, and it produced exactly one
USDC Transfer log. The 20 seed transfers are read from
`arc-usdc-transfers-2026-12-08.csv` in the same directory. It calls
the RPC with curl and a curl User-Agent, because the endpoint rejects
the default Python User-Agent. For each transfer it reads the
recipient's and sender's USDC balances with balanceOf calls at the
block before the transfer's block, the sender's balance again at the
transfer's own block, and whether the recipient is a contract with
eth_getCode at the transfer's block. The balances are the state at
the end of the previous block, not the exact balance at the moment
the transfer runs: a receipt earlier in the same block could change
the balance before the transfer executes.

A re-scan is expected to find the same transfers, because the chain
is immutable, but that is not guaranteed; the definitive way to check
the sample is the recorded hashes (Step 1b).

## Step 1b — Re-verify the same 100 transfers by hash (no re-scan)

```
python3 verify-arc-100.py
```

For each of the 100 recorded hashes it re-fetches the transaction,
receipt, block header, and balances from the public RPC and compares
block, status, gas used, total fee, base-fee part, priority-fee part,
amount, recipient previous-block balance, sender previous-block
balance, sender after balance, and recipient contract status with the
CSV. Exit code 0 when every transfer matches, 1 when any transfer
mismatches or is missing.

Verified Dec 9, 2026: **100 match, 0 mismatch**.

## Step 2 — Recompute the headline numbers from the CSV

Median fee $0.00126, mean $0.00154, cheapest $0.00104, highest
$0.00365, median base-fee part $0.00098, median priority fee
$0.00028 (27% of the total on average), base fee 20 Gwei in all 100
transfers, gas clusters 84 transfers at 42,682-49,480 gas and 16 at
73,938-73,962 gas, fee-amount correlation -0.05. All are direct
statistics of the CSV columns (fee_usdc, base_fee_usdc,
priority_fee_usdc, gas_used, amount_usdc).

## Step 3 — Re-check the same-block exceptions

```
python3 verify-same-block.py
```

For each of the 13 low-cluster zero-balance transfers it lists the
USDC Transfer logs to the same recipient in the same block and
compares each log's transaction index with the transfer's own.
Expected result: 0 of 13 had a prior receipt in the same block.
Limit: this check covered only those 13 exceptions. For the other 87
transfers, a same-block prior receipt was not checked.

## Step 4 — Rebuild the infographic

```
pip install -r requirements.txt
python3 build-m11-image-v3.py
```

The Explorer screenshot inside the infographic is the real Dec 8,
2026 capture, recovered from the v2 image (the original /tmp capture
was lost); the script crops it out of
`mission11-arc-tested-ep01.png`.

## Known limits

- The public RPC does not support debug_traceTransaction or
  trace_transaction, so the mechanism behind the gas gap cannot be
  settled from this endpoint. A trace-capable endpoint or the
  Explorer's trace view is the next step.
- The sample is one quiet 7.7-hour window, plain transfer() calls
  only, base fee never off its 20 Gwei floor.
- Balances are the state at the end of the block before the
  transfer's block, not the exact balance at execution time. The
  same-block receipt check covered only the 13 low-cluster
  zero-balance exceptions.
