# Monthly margin report

**Try it first** with `python3 demo.py`. Three fictional accounts contribute $15 together, yet two individually lose $14 combined. No setup, uploads or credentials. The example database is temporary.

Already using Vyldor Connect with SQLite? Run this beside your database from a trusted checkout. No third-party packages, payment credentials, exports or cloud account needed.

```sh
python3 monitor.py /absolute/path/to/usage.db --target 30
```

The report selects the last two completed calendar months in UTC, including paid accounts with zero usage. It shows the contribution left after listed direct costs, losses hidden by profitable accounts and the number of accounts that would miss the target even if AI were free. Revenue is held constant in the cost-cut scenario. No forecasts are counted as realized savings. Nothing writes to the database or changes a customer's access.

For other SQLite databases, expose two read-only views once. Limit them to the same group of paying customers in USD. Use one net payment total per account per month after refunds, excluding sales tax. Include zero-use payers and verify that no costs are unassigned. Do not mix in unpaid accounts or missing data.

| View | Columns in addition to month |
| --- | --- |
| vyldor_monthly | account, units, revenue_usd, ai_usd, other_usd |
| vyldor_totals | accounts, units, revenue_usd, ai_usd, other_usd |

Month is YYYY-MM. Use unique nonempty text account codes, integer counts and unsigned USD decimal text up to 8 places. Zero revenue, missing values, duplicate accounts and unreconciled amounts halt the report. Source the monthly control row independently from billing and provider totals. Identical errors in both views cannot be detected. Output excludes identifiers. Aggregates are commercially sensitive.

## Late provider charges

The default report is provisional unless a third view, `vyldor_close(month,billing_final,usage_final)`, has exactly one row per selected month with both flags set to integer 1. Derive these flags from independent billing and usage close signals. A calendar boundary alone cannot prove completeness. A correction requires reopening the affected month until both sources reconcile again.

Run `python3 monitor.py /absolute/path/to/usage.db --require-closed` for strict mode. The scheduled job always uses this mode. If confirmation is missing, it emits a notice and exits with an error without publishing amounts. After a delayed close, rerun the job in the same calendar month. The script recomputes from scratch each time.

## Optional automatic delivery on Linux

First verify the local output for your own data. On a server with working cron mail delivery, generate a dedicated crontab block with your approved private inbox. This only **prints** the configuration.

```sh
python3 schedule.py /absolute/path/to/usage.db finance@example.org --target 30
```

Replace the example address. Review and append the generated block at the very end of the reporting user's crontab, once. Never overwrite existing jobs. It runs on the fifth at 09:15 in server time with the Python interpreter used to generate it. Cron sends stdout or errors through your own configured mail system. Verify delivery privately before relying on it. If mail is unavailable, schedule the monitor in your existing job runner and capture the exit status and output there. Remove the block to stop. Use a dedicated read-only reporting user and protect the checkout from modification.

[Give private feedback](mailto:hello@vyldor.com?subject=Monthly%20check%20feedback) on what changed or what was unclear. Please omit data and credentials. We ask separately before publishing comments.
