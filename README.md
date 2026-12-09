# Arc, Tested

Independent, reproducible onchain research and empirical measurements of the Arc ecosystem.

Each episode measures one real claim about Arc against the chain itself: read-only, no wallet connected, no transaction sent, no funds moved. Data, scripts, and method are published with every episode so anyone can reproduce the numbers.

## Episodes

- **Episode 01 — What does a USDC transfer actually cost on Arc?** ([episode-01](episode-01/)) — 100 plain USDC transfers, Dec 8, 2026. Median total fee $0.00126 against a $0.001 docs target; the base-fee part matches the target almost exactly ($0.00098); 16 of 100 transfers used about 51% more gas, and the cause is still open.

## How to reproduce an episode

See `episode-01/REPRODUCE.md`. In short: re-collect the sample with the collection script (fixed start block, never the latest block), or re-verify the exact recorded sample by hash with the verification script.

## Verification

Episode 01, verified Dec 9, 2026 with `episode-01/verify-arc-100.py`: **100 match, 0 mismatch**. Every transfer was re-fetched by its recorded hash from the public RPC and compared with the CSV on block, status, gas used, total fee, base-fee part, priority-fee part, amount, recipient previous-block balance, sender previous-block balance, sender after balance, and recipient contract status. The script exits 0 on a full match and 1 on any mismatch.

## Data columns

`arc-usdc-transfers-100.csv` columns: hash, block, timestamp, from, to, amount_usdc, gas_used, gas_price_gwei, base_fee_gwei, priority_fee_gwei, fee_usdc, base_fee_usdc, priority_fee_usdc, status, recipient_balance_before_usdc, sender_balance_before_usdc, sender_balance_after_usdc, recipient_is_contract.

Note on balances: `recipient_balance_before_usdc` and `sender_balance_before_usdc` are the balances at the end of the block before the transfer's block (previous-block balances), read with `balanceOf` at block N-1. They are not the exact balances at the moment the transfer runs: a receipt earlier in the same block could change the balance before the transfer executes. The same-block receipt check in Episode 01 covered only the 13 low-cluster zero-balance exceptions.

## License and image credits

Code in this repository is released under the MIT License (see `LICENSE`). The Episode 01 infographic is original work by the author, except for the embedded Explorer screenshot, which is a capture of the public Arc Explorer (https://explorer.arc.io) taken Dec 8, 2026, used for illustration with its source credited in the image.

## Scope

This is measurement, not financial advice. Findings describe the sampled window only; see each episode's Limitations section.
