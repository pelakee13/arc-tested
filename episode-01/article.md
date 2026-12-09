# Arc, Tested: Episode 01

I analyzed 100 USDC transfers on Arc. The fees were predictable, but one gas pattern stood out.

Sixteen transfers used 51% more gas than the other eighty-four. Same token, same kind of transfer, same quiet day. That was the part I could not leave alone.

I started with a simple claim. Arc (@arc) says a stablecoin transfer should cost about $0.001. It is a design target under normal load, not a measured result, and I wanted to see what real transfers actually cost. So I measured 100 of them, one by one, read-only from the public RPC and the Explorer. No wallet connected, no transaction sent.

The sample is 100 plain transfer() calls to the native USDC token (0x3600000000000000000000000000000000000000, 6 decimals). Twenty come from an earlier 20-transfer check. Eighty are new, found by scanning 58,500 blocks backward from the fixed block 35,290,820, in 500-block slices. A transfer counted only if it was successful, its input started with the transfer() selector 0xa9059cbb, it went directly to the token contract, and it produced exactly one USDC Transfer log. No swaps, no mints, no router calls.

For each transfer I recorded the fee, gas used, effective gas price, and the block's base fee, then split the fee into its base part and its priority part. I read the recipient's and sender's USDC balances with balanceOf calls at the block before the transfer's block. That is the state at the end of the previous block, not the exact balance at the moment the transfer runs, because a receipt earlier in the same block could change the balance before the transfer executes. I read the sender's balance again at the transfer's own block, and I checked whether the recipient is a contract with eth_getCode at the transfer's block.

The transfers span Dec 8, 2026, 04:44 to 12:27 UTC, about 7.7 hours. Amounts run from $0.000001 to $2,799.95. Chain ID 5042.

Here is what they actually cost. In this sample, the median fee was $0.00126. Mean: $0.00154. Cheapest: $0.00104. Highest: $0.00365. So the typical transfer cost 1.26 times the docs target, and the average 1.54 times. Even the cheapest one was 4% above target. Nine out of ten cost $0.00225 or less, so the tail is real but short.

Fees do not scale with the amount moved. The $2,799.95 transfer cost $0.00126, basically the same as a $0.01 transfer. Across the sample, the correlation between amount and fee is -0.05, effectively zero.

A transfer's fee is gas used times gas price, and the gas price has two parts that move independently. The base fee is the protocol's price per unit of gas. In all 100 transfers it sat exactly at its 20 Gwei floor. It never moved once. The base-fee part of a typical transfer was $0.00098, which matches Arc's target of about $0.001 almost exactly. On that measure, the chain did what the docs say.

The priority fee is the tip the sender chooses. It ranged from 1 to 30 Gwei, median 5.66 Gwei, worth a median $0.00028. On average it was 27% of the total fee. The gap between the $0.001 target and the $0.00126 median total is mostly this tip, not the protocol raising its price.

Gas used is the third number, and it is where the surprise is. Eighty-four transfers used 42,682 to 49,480 gas, typically about 48,950. Sixteen used 73,938 to 73,962 gas, about 51% more. The high cluster is strikingly tight. All 16 land within 24 gas of each other.

In this sample, the pattern follows the recipient's previous-block balance. Every one of the 16 high-gas transfers went to a recipient with zero USDC balance before the transaction. But the reverse is not true:

| Recipient previous-block balance | Recipient type | Transfers | Gas used | Median gas |
|---|---|---|---|---|
| Zero | Regular address | 17 | 48,962 to 73,962 | 73,950 |
| Zero | Contract | 12 | 48,926 to 48,962 | 48,950 |
| Positive | Regular address | 37 | 42,682 to 49,420 | 48,938 |
| Positive | Contract | 34 | 48,938 to 49,480 | 49,209 |

Sixteen of the 17 zero-balance regular addresses land in the high cluster, and one does not. All 12 zero-balance contracts stay in the low cluster. So a zero balance lines up with the high cluster for regular addresses in this sample, but it does not explain the pattern on its own. The definite cause is not proven, and I am not claiming one.

One thing I did check: a receipt earlier in the same block. A balance read at the previous block would show zero even if the recipient had already received USDC earlier in the transfer's own block. I checked that for all 13 low-cluster zero-balance transfers by listing the USDC Transfer logs to the same recipient in the same block and comparing each log's transaction index with the transfer's own. Every one of the 13 had exactly one such log, its own, and none earlier. So a same-block prior receipt does not explain any of the 13. That check covered only those 13 exceptions. For the other 87 transfers, a same-block prior receipt was not checked, so their previous-block balances carry the same limitation: end of the previous block, not a verified balance at execution time.

One more detail from the data: the two lowest-gas transfers in the sample, 42,682 gas, were self-transfers, from an address to itself.

I tried to settle the mechanism with a transaction trace. The public RPC does not support debug_traceTransaction or trace_transaction, so that step is blocked on this endpoint. The correlation is solid. The cause is still open, and that is the next thing to test.

Some honesty about the limits. This is one quiet window, about 8 hours, and plain transfer() calls only. Most candidate transactions during the scan were contract calls, swaps, or mints, and they were excluded, so nothing here describes those kinds of transfers. The sample was built by scanning backward from the fixed block 35,290,820, not from the latest block. A re-scan is expected to find the same transfers, because the chain is immutable, but that is not guaranteed; the definitive way to check the sample is the recorded hashes. The sample is time-clustered: the scan covered about 16 hours of blocks but found no plain transfers at all in the first 8 of them, so overnight hours are barely represented. The base fee never left its floor, so nothing here describes a busy period. And 100 transfers is a small sample.

The full dataset, scripts, and method are published at https://github.com/pelakee13/arc-tested so anyone can reproduce the numbers independently.

So where does that leave the $0.001 target? About right where it counts. In this sample, the median base-fee part was $0.00098, essentially the target. What a sender actually pays is higher, a median $0.00126, because of the priority tip, and the highest observed fee was $0.00365. Fees stayed under a cent, they did not scale with the amount moved, and the base fee never moved off its floor in this window. The open question is the 51% gas gap: 16 of the 17 transfers to regular addresses with zero previous-block USDC balance landed in the high cluster, and one did not. The pattern is clear for that group, the cause is not, and that is what Episode 02 should chase.

Sources

Arc docs, gas and fees: https://docs.arc.io/arc/references/gas-and-fees
Arc docs, stable fee design: https://docs.arc.io/arc/concepts/stable-fee-design
Arc docs, connect to Arc (chain ID 5042, RPC): https://docs.arc.io/arc/references/connect-to-arc
Arc Explorer, native USDC token: https://explorer.arc.io/token/0x3600000000000000000000000000000000000000
Data and code: https://github.com/pelakee13/arc-tested: 100 transfers CSV, collection script, hash verification, and reproduction instructions. Collected Dec 8, 2026 via https://rpc.mainnet.arc.io.

Disclosure

AI-assisted research and drafting. All numbers recomputed from onchain data with Python. No wallet connected, no transaction sent, no funds moved. This is a measurement, not financial advice.
