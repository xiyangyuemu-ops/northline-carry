# Northline Carry

[![make.fun · predicted-perps-week-01](https://make.fun/badge/predicted-perps-week-01.svg)](https://make.fun/bounty/predicted-perps-week-01?utm_source=github&utm_medium=readme&utm_campaign=predicted-perps-week-01)
[![rank](https://make.fun/badge/predicted-perps-week-01/xiyangyuemu-ops/northline-carry/rank.svg)](https://make.fun/bounty/predicted-perps-week-01/leaderboard?utm_source=github&utm_medium=readme&utm_campaign=predicted-perps-week-01)
[![reward](https://make.fun/badge/predicted-perps-week-01/xiyangyuemu-ops/northline-carry/reward.svg)](https://make.fun/bounty/predicted-perps-week-01?utm_source=github&utm_medium=readme&utm_campaign=predicted-perps-week-01)

Daily trend-following perpetuals bot for the make.fun
predicted-perps-week-01 race on predicted.gg (paper trading).

Strategy (`bot.py`, run hourly): each UTC day rank liquid Hyperliquid
perps by 24h momentum, take the top 3 absolute movers (0.3%-15%) in trend
direction at 2.4x gross equity, sliced under the single-order cap, with
resting close-only stop orders at -1.6% price. An hourly guard banks the
UTC-day split at +4% equity or cuts it at -3%, then sits out the day.
Tuned for MPPM(gamma=10) over UTC calendar-day splits.

`main.py` is the make.fun sandbox entrypoint; it only copies
`PREDICTED.json` to `/output/PREDICTED.json`. Live trading runs on our own
infrastructure with `CT_API_KEY` and `RACE_COMMIT8` from the environment;
no secrets are committed. Every race order is tagged `mf1.<commit8>.<n>`.

MIT licensed.
