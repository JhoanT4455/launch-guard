# launch-guard

[![test](https://github.com/JhoanT4455/launch-guard/actions/workflows/test.yml/badge.svg)](https://github.com/JhoanT4455/launch-guard/actions/workflows/test.yml)

Two checks around the start of an A/B test, in Python without dependencies.

**Before:** do two tests touch the same page, visitors and dates?
**After:** is the new version breaking something?

```bash
python launch_guard.py after examples/after.json
```

```text
OK    split          6120 and 6075 visitors
STOP  add to cart    B is clearly worse. A 8.01%, B 6.11%
OK    checkout       A 3.79%, B 3.31%
STOP  script errors  14 in A, 71 in B
OK    speed          Main image after 2150 ms in A, 2240 ms in B
```

The exit code is 1 when something says STOP, so a scheduled job can send an alert.

## It never names a winner

Looking at a test every day and stopping on a good day gives false winners. This tool only looks for damage. The result is read once, on the planned date, with [ab-test-math](https://github.com/JhoanT4455/ab-test-math).

## Limits you can change

| Limit | Default | Meaning |
|---|---|---|
| `split_p` | 0.01 | How strange a split must be to count as broken |
| `harm_p` | 0.01 | How sure we are that B is worse |
| `min_visitors` | 500 | Below this, the answer is WAIT |
| `error_rise` | 0.005 | More script errors per visitor in B |
| `slower_ms` | 200 | Slower main image in B |

These are starting points. Set them for each store.

It checks a 50/50 split with two versions. Every extra look adds a small chance of a false alarm, so check at 1, 24 and 48 hours and not every minute.

Run the tests with `python -m unittest discover -s tests -t .`
