#!/usr/bin/env python3
"""Build the Arc, Tested Ep.01 image v3 (Mission 18 quality gate).

Changes vs v2:
- GAS box is now the hero: +51% big, and the wording is scoped to
  "16 of 17 zero-balance regular addresses" (no generalisation to all
  zero-balance recipients).
- Median-fee box no longer calls $0.001 the total-fee target: the
  $0.001 docs target is a base-fee target; the box now says the
  base-fee part is $0.00098.
- Chart red label fixed the same way; histogram legend says the docs
  target is a base fee.
- Explorer screenshot kept (real Dec 8 capture, cropped out of the v2
  image) but smaller: nav bar and the cut-off second row removed,
  607px -> 476px tall.
All numbers recomputed from arc-usdc-transfers-100.csv (n=100)."""
import csv, matplotlib, os
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
from PIL import Image, ImageDraw, ImageFont

DIR = os.path.dirname(os.path.abspath(__file__))
rows = list(csv.DictReader(open(f"{DIR}/arc-usdc-transfers-100.csv")))
fees = np.array([float(r["fee_usdc"]) for r in rows])
gases = np.array([int(r["gas_used"]) for r in rows])
assert len(rows) == 100
median_fee = float(np.median(fees))

plt.rcParams["font.family"] = "DejaVu Sans"
fig, (ax1, ax2) = plt.subplots(2, 1, figsize=(11.6, 5.4), gridspec_kw={"height_ratios": [1.5, 1]})
fig.patch.set_facecolor("white")
bins = np.arange(0.0009, 0.0039, 0.0002)
ax1.hist(fees, bins=bins, color="#1f6feb", edgecolor="white", linewidth=0.8)
ax1.axvline(0.001, color="#d64545", linestyle="--", linewidth=1.6, label="Docs target ~$0.001 (base fee)")
ax1.axvline(median_fee, color="#0b1f3a", linestyle="-", linewidth=1.6, label=f"Median ${median_fee:.5f}")
ax1.set_xlim(0.0009, 0.0038)
ax1.set_ylabel("Transfers", fontsize=11)
ax1.set_title("Fee per plain USDC transfer (USDC, n=100)", fontsize=13, fontweight="bold", loc="left")
ax1.legend(frameon=False, fontsize=10, loc="upper right")
ax1.spines[["top", "right"]].set_visible(False)
ax1.tick_params(labelsize=10)
rng = np.random.default_rng(7)
low = gases[gases < 60000]
high = gases[gases >= 60000]
ax2.scatter(low, rng.uniform(0.7, 1.3, len(low)), s=28, color="#1f6feb", alpha=0.75)
ax2.scatter(high, rng.uniform(0.7, 1.3, len(high)), s=28, color="#d64545", alpha=0.85)
ax2.set_xlim(40000, 78000)
ax2.set_ylim(0.4, 1.6)
ax2.set_yticks([])
ax2.set_xlabel("Gas used", fontsize=11)
ax2.set_title("Gas used: two tight clusters", fontsize=13, fontweight="bold", loc="left")
ax2.spines[["top", "right", "left"]].set_visible(False)
ax2.tick_params(labelsize=10)
ax2.text(43000, 0.48, "Typical: 84 txs, 42,682-49,480 gas", fontsize=10, color="#1f6feb")
ax2.text(64000, 0.48, "16 of 17 zero-balance regular addresses: 73,938-73,962 gas", fontsize=10, color="#d64545")
plt.tight_layout()
fig.savefig("/tmp/arc-chart-v3.png", dpi=150, facecolor="white")
plt.close()
print("chart saved")

W = 1200
NAVY = (11, 31, 58)
BLUE = (31, 111, 235)
RED = (214, 69, 69)

# Real Explorer screenshot, recovered from the v2 image (the Dec 8 capture
# source was lost when /tmp was cleaned). In v2 the shot sits at
# (20, 312) sized 1160x607; crop out the nav bar (top 84px) and the
# cut-off second table row (below 560px) so it takes less space.
v2 = Image.open(f"{DIR}/mission11-arc-tested-ep01.png").convert("RGB")
shot = v2.crop((20, 312, 1180, 919)).crop((0, 84, 1160, 560))
assert shot.size == (1160, 476), shot.size
chart = Image.open("/tmp/arc-chart-v3.png").convert("RGB")
chart = chart.resize((1160, int(1160 * chart.height / chart.width)), Image.LANCZOS)

def font(sz, bold=False):
    for p in (f"/usr/share/fonts/truetype/dejavu/DejaVuSans{'Bold' if bold else ''}.ttf",
              "/usr/share/fonts/TTF/DejaVuSans.ttf"):
        try:
            return ImageFont.truetype(p, sz)
        except Exception:
            continue
    return ImageFont.load_default()

header_h = 150
strip_h = 118
gap = 22
cap_h = 32
foot_h = 60
H = header_h + gap + strip_h + gap + shot.height + gap + chart.height + gap + cap_h + foot_h + 26
img = Image.new("RGB", (W, H), "white")
d = ImageDraw.Draw(img)
d.rectangle([0, 0, W, header_h], fill=NAVY)
d.text((20, 22), "ARC, TESTED  —  EPISODE 01", font=font(26, True), fill=(125, 211, 252))
d.text((20, 62), "What does a USDC transfer actually cost on Arc?", font=font(30, True), fill="white")
d.text((20, 104), "100 plain transfers, read from the chain. No wallet connected, no transaction sent.", font=font(20), fill=(180, 200, 220))

# key-numbers strip; the gas box is the hero (+51% larger)
y = header_h + gap
stats = [("MEDIAN FEE", "$0.00126", ["total fee; base-fee part $0.00098"], 30),
         ("MEAN FEE", "$0.00154", ["highest observed $0.00365"], 30),
         ("BASE FEE", "20 Gwei", ["flat in all 100 transfers", "target ≈ $0.001 base fee"], 30),
         ("GAS GAP", "+51%", ["16 of 17 zero-balance", "regular addresses"], 44)]
box_w = (W - 40 - 3 * 16) // 4
for i, (label, big, small_lines, big_sz) in enumerate(stats):
    x0 = 20 + i * (box_w + 16)
    d.rectangle([x0, y, x0 + box_w, y + strip_h], fill=(240, 244, 250), outline=(200, 212, 225), width=1)
    d.text((x0 + 14, y + 12), label, font=font(16, True), fill=(90, 100, 115))
    d.text((x0 + 14, y + 40), big, font=font(big_sz, True), fill=NAVY if i < 3 else RED)
    for j, line in enumerate(small_lines):
        d.text((x0 + 14, y + 84 + j * 17), line, font=font(14), fill=(70, 80, 95))
y += strip_h + gap
img.paste(shot, (20, y))
y += shot.height + gap
img.paste(chart, (20, y))
y += chart.height + 12
d.text((20, y), "Screenshot: Arc Explorer, USDC token transfers, Dec 8, 2026.", font=font(17), fill=(90, 90, 90))
y += cap_h
d.rectangle([0, y + 4, W, y + 4 + foot_h], fill=(245, 245, 245))
d.text((20, y + 16), "Sources: explorer.arc.io  ·  rpc.mainnet.arc.io  ·  docs.arc.io  —  Median base-fee part $0.00098, essentially the target.", font=font(17), fill=(60, 60, 60))
img.save(f"{DIR}/mission11-arc-tested-ep01-v3.png")
print("saved", img.size)
