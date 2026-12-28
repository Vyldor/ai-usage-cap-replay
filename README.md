# Vyldor · AI cost checks

[Open Revenue Recovery in Vyldor](https://www.vyldor.com/app/recovery) · [Listed on FinOps Hub](https://hub.finopsweekly.com/open-source/vyldor-ai-usage-cap-replay)

For a fixed per-minute USD plan, use Stripe and a US Vapi account to check the previous UTC calendar month. Approve access in the browser. Confirm missing plan details in the app. Connection sessions expire within an hour. Use workspaces without customer contact details, messages or sensitive data.

[Local Vapi and Stripe monitor](RECOVERY.md) · [Start with one file](START.md) · [Monitor Vapi assistants](VAPI.md) · [Watch an OpenRouter key](WATCH.md) · [Check a customer without a file](https://vyldor.github.io/voice-ai-margin/quick.html) · [Match billed retries](RECONCILE.md)

Try `python3 -I watch.py --demo` offline. With a configured monthly cap and a standard key already in your environment, `python3 -I watch.py --watch` checks the budget every 15 minutes. Monitoring only.

## Testing a $29 AI subscription on 1,056,000 requests

**A 1,200-request cap gave our simulated plan a 50.21% margin in July. In August the same cap would have blocked 78.90% of requests and left only 34.51% after model costs.**

These are simulations on [FreeInference’s public trace](https://huggingface.co/datasets/harvardMadsys/freeinference_agentic_trace). The request order and token counts come from the trace. It records coding agents, where one task can take many requests, so a 1,200-request limit doesn’t carry over to a chat product. We invented the subscription and token prices. One active user stands in for one paid account. We have no evidence about what those people paid or would pay.

Run `python3 demo.py` for a fictional month where the business is ahead $15 while two of its three customers lose money.

[Check actual paid amounts monthly](MONITOR.md) · [Try two amounts in your browser](https://vyldor.github.io/voice-ai-margin/quick.html)

## Find a cap from your own database

Run the [local check](#local-check) with a monthly price and target margin. It finds the largest uniform request limit that would have hit your target on that month's traffic. It reports how many requests and accounts would have been affected, including accounts still underwater. No upload, API key, Python packages or account required.

## Try it in 20 seconds

Download the [ZIP](https://github.com/Vyldor/ai-usage-cap-replay/archive/refs/heads/main.zip), unzip it and run `python3 cap_replay.py` in the extracted folder with Python 3.11 or newer. This example runs offline and reads the included results. It starts with two invented users.

| Cost of four requests in order | Total | Estimated saving from dropping one | Cost of the request actually dropped | Money left from \$29 |
|---|---:|---:|---:|---:|
| \$14, \$10, \$7, \$1 | \$32 | \$8 | \$1 | −\$2 |
| \$1, \$7, \$10, \$14 | \$32 | \$8 | \$14 | \$11 |

An average gives both users the same answer. A three-request limit leaves one user underwater. If you have request costs, sort them by account and service order before setting a quota.

## What happened on the public data

We used each month's traffic to set a limit and held that limit fixed for the next month. Each limit equals \$29 divided by that month’s average cost per request, rounded down to two significant digits. We checked June → July and July → August. The two July rows answer different questions.

| Limit set in | Month replayed | Requests per user allowed | Active users affected | Requests blocked | Users still at a loss | Margin |
|---|---|---:|---:|---:|---:|---:|
| June | June | 1,700 | 13 / 63 | 66.92% | 9 | 53.26% |
| June | July | 1,700 | 35 / 121 | 70.95% | 30 | 37.05% |
| July | July | 1,200 | 39 / 121 | 76.69% | 12 | 50.21% |
| July | August | 1,200 | 77 / 184 | 78.90% | 45 | 34.51% |

**Without a limit, the plan would lose money in every month.** The low margins above are still far better than doing nothing. That holds only if the people we stop keep paying.

| Month | Revenue | Model cost without a limit | Margin without a limit | Users at a loss |
|---|---:|---:|---:|---:|
| June | \$1,827 | \$2,108.83 | −15.43% | 14 / 63 |
| July | \$3,509 | \$7,616.48 | −117.06% | 40 / 121 |
| August | \$5,336 | \$19,676.16 | −268.74% | 78 / 184 |

**Would we ship it?** No. Our working thresholds were 50% margin, at most 10% of users at a loss, and at most 20% reaching the cutoff. Even in July, 39 of 121 users would have run out under the 1,200 rule. Both limits failed the reach check in their first month.

In the two following months, replaying actual order gave \$98.66 and \$258.00 more avoided cost than estimating from each user’s monthly average. These gaps are only 1.86% and 1.62% of the estimates. The bigger problem here was how much changed between months. Request order matters, but it does not explain the whole result.

## Check the arithmetic

In August we modeled \$5,336 in revenue across 184 users and \$19,676.16 of model cost. Removing all requests after each user’s first 1,200 would avoid \$16,181.51. Remaining direct cost would be \$3,494.65. The margin is (\$5,336 − \$3,494.65) ÷ \$5,336.

August had 606,783 recorded requests. The limit would discard 478,756. We counted a user as affected only when at least one request would be blocked. Breaking even counts as zero loss. See [the full aggregates](results.json) for exact amounts.

### Reproduce from the public trace

```bash
python3 -m unittest -v
uv run --python 3.12 --with pyarrow==27.0.0 cap_replay.py --reproduce
```

The second command requires [uv](https://docs.astral.sh/uv/), a recent curl with HTTP range support, and internet access to install the dependency and read public data. It reads pinned Parquet metadata and selected byte ranges. It checks all included results. No paid API, signup, customer dataset or Vyldor installation is needed.

- [Pinned revision and 16 weekly releases](https://huggingface.co/datasets/harvardMadsys/freeinference_agentic_trace/tree/f65ece8f88f53e3d4e86766b565b8bc3f79344b1/release). We selected the three complete UTC months from June to August 2026 by request start. We included child sessions. There were no timestamp ties at the tested cutoffs.
- We assumed \$1 per million uncached input tokens, \$0.10 per million cached input tokens and \$4 per million output tokens. Missing cache counts were treated as zero on 53,277 requests. Four cache counts above input were limited to input. No missing input or output counts in these months.
- Each request consumes one unit. Prices use integer hundred-millionths of a dollar. The average estimate rounds per user. Chronological replay sums the original cost after the cutoff.
- The model assumes all users stay, other direct costs are zero, and suppressing later requests costs nothing. Real users can leave, change behavior or miss an important task. Blocking a request can also change the caching or execution of subsequent tasks. One free service cannot stand in for all AI products.

## What did a delivered result cost?

[Match jobs, retries and itemized charges](RECONCILE.md) to find spend on failed jobs and unmatched charges. Try the offline example with `python3 reconcile.py --demo`.

## Local check

Use Python 3.11+, Bash and the SQLite CLI. From the extracted repository, adapt [month.sql](month.sql) once to your schema, plan and closed UTC billing window. The example uses November 2026. Select only active, paying accounts at one net USD price, with one row per billable request. Use a unique event ID for timestamp ties. Include chargeable retries. Validate your totals against billing first. Each cost must be nonnegative decimal USD with up to eight places, no exponent notation. Use decimal text for very small costs.

```sh
bash check-month.sh /absolute/path/to/usage.db 29 50
```

This checks a $29 subscription against a 50% model-only margin. SQLite opens read-only. The Python process gets three local fields per line via standard input (numeric group, one-based request sequence, cost in USD, tab separated). It adds costs by request position across accounts in one pass. Memory after the query scales with the longest account history. You can run the command again each month with an updated window.

Try this tiny example without a database:

```sh
printf '1\t1\t4\n1\t2\t9\n2\t1\t5\n' | python3 plan.py --price 10 --target 50
```

Two $10 accounts cost $18. Limiting each to one request would avoid $9, block one request for one customer, and leave $11. The output is a simulation. Nothing is enforced.

- **candidate** means review blocked requests, affected customers and remaining losses before considering a limit. The margin target is for the group as a whole.
- **no_cap_needed** means the observed month already met the target.
- **no_positive_cap** means even the first request per customer would exceed budget. Review price or unit cost.

Revenue is held constant. Inactive subscriptions, churn, changes in behavior, taxes and unlisted costs are excluded. Test another month before acting. The command never changes production limits.

**Tried a real month?** [Send candid feedback](mailto:hello@vyldor.com?subject=Local%20replay%20feedback). What decision, if any, did this change? Where did you get stuck? No numbers, customer identifiers or logs needed. We will ask separately before quoting you.

## Try the same question on your own plan

To see which of your own customers cost more than they pay, load one month into the [free check](https://www.vyldor.com/check?from=github). It reads the table in your browser and needs no account.

If you already know who they are, [Autopilot](https://www.vyldor.com/autopilot?from=github) reads payments from Stripe and can stop a customer when their AI use has cost what they paid. It is an early version that no company has used yet, and it only watches for the first three days.

This is a Vyldor experiment. If you are deciding between a usage limit and a price change, [tell us which decision you face](mailto:hello@vyldor.com?subject=Usage%20limit%20replay). One line is enough. We can send a local read-only option for SQLite or PostgreSQL. No call needed. Keep user rows, prompts, keys and database access on your side.

## Source and credit

We derived the aggregates from FreeInference Agentic Trace by William Nixon, Muxin Tian, Yunjia Zheng, Haryadi S. Gunawi and Juncheng Yang. [Study](https://arxiv.org/abs/2612.11778) · [Data project](https://github.com/HarvardMadSys/freeinference_agentic_trace) · [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). We grouped usage by month, simulated prices and applied the cutoffs. The original authors have no involvement with Vyldor.

The code is under the [MIT License](LICENSE). The figures in `results.json` come from the trace, so keep the credit above if you reuse them.

An AI assistant did the analysis and wrote this text for the account holder.
