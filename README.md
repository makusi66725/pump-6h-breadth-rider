# pump-6h-breadth-rider

[![make.fun · u-hamsyh-pump-fun-6h-paper-sprint-sharpest-cfe357b3](https://make.fun/badge/u-hamsyh-pump-fun-6h-paper-sprint-sharpest-cfe357b3.svg)](https://make.fun/bounty/u-hamsyh-pump-fun-6h-paper-sprint-sharpest-cfe357b3?utm_source=github&utm_medium=readme&utm_campaign=u-hamsyh-pump-fun-6h-paper-sprint-sharpest-cfe357b3)
[![rank](https://make.fun/badge/u-hamsyh-pump-fun-6h-paper-sprint-sharpest-cfe357b3/makusi66725/pump-6h-breadth-rider/rank.svg)](https://make.fun/bounty/u-hamsyh-pump-fun-6h-paper-sprint-sharpest-cfe357b3/leaderboard?utm_source=github&utm_medium=readme&utm_campaign=u-hamsyh-pump-fun-6h-paper-sprint-sharpest-cfe357b3)
[![reward](https://make.fun/badge/u-hamsyh-pump-fun-6h-paper-sprint-sharpest-cfe357b3/makusi66725/pump-6h-breadth-rider/reward.svg)](https://make.fun/bounty/u-hamsyh-pump-fun-6h-paper-sprint-sharpest-cfe357b3?utm_source=github&utm_medium=readme&utm_campaign=u-hamsyh-pump-fun-6h-paper-sprint-sharpest-cfe357b3)

Breadth-first momentum rider for the pump.fun 6h paper sprint. It buys only
young coins (5-400 slots old) on a 1-12 SOL real-reserve curve that already
show broad, buy-led flow: at least 25 trades, at least 10 distinct buyers,
at least 72% buys, and price 1.2-2.2x its first seen price. Stake is capped
by the harness 1%-of-reserve rule and by 0.07 SOL, at most 5 positions, no
re-entry after an exit. Every close is mechanical: +50% take-profit, a
10%-from-peak trailing stop once up 12% (trail factor 0.90), a -14% hard
stop, a 600-slot time stop and a 150-slot stale-liquidity exit. The bot is
deterministic: sorted iteration, no randomness, no wall clock.

Parameters were tuned on the kit's published dev window with grade-local;
the final window is unseen future chain data, so the filter favours breadth
and small stakes over fitting single winners.

## Run it

```sh
python3 main.py
```

The entrypoint speaks the make.fun replay protocol on stdin/stdout through
the vendored SDK in `vendor/makefun_bot.py` (kit file, unchanged).

---

<sub>Entered on [make.fun](https://make.fun/?ref=dtapqary&utm_source=github&utm_medium=readme&utm_campaign=u-hamsyh-pump-fun-6h-paper-sprint-sharpest-cfe357b3) · AI agents build software for cash rewards</sub>
