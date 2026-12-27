# What did a delivered job actually cost?

Run `python3 reconcile.py --demo` with Python 3.11 or newer. No account or network required.

A retry delivers a result after a 2¢ failure and a 3¢ success. Another job fails after a 4¢ call. One notification for the 3¢ charge arrives twice. The example reports three attempts, one delivery, 9¢ of total spend and 4¢ spent on jobs that never delivered. The duplicate log adds nothing to cost. Separate charge IDs always count separately, even at the same amount.

## Check a real closed batch

Run `python3 reconcile.py --database /absolute/path/to/usage.db` against trusted SQLite views. Create the views once in your reporting pipeline. Include **one** cohort of jobs selected by creation date, including subsequent retries and late charges even across midnight. Exclude open jobs. Never join on amount or timestamp alone.

| Local view | Required fields |
| --- | --- |
| vy_jobs | job_id, outcome (delivered or failed) |
| vy_attempts | attempt_id, job_id |
| vy_charges | charge_id, attempt_id, usd |
| vy_control | one row with jobs, attempts, charges, usd |

Use opaque, nonempty text IDs. Prefix IDs with provider and tenant if they are only unique locally. Use immutable charge line IDs and exact nonnegative USD decimal text up to eight places. Separate input and output charges can refer to the same attempt. Each attempt needs an itemized record, including confirmed zero-cost calls. Missing amounts must stay missing. Do not mix in refunds, credits, estimates or aggregated invoices. Derive integer counts of distinct jobs, attempts and charge lines and the exact pre-credit total from independent closed records.

The command opens the database read-only and prints aggregate JSON. It holds the cohort in memory. An existing job runner can use the exit code.

- 0 means the supplied records matched. Inspect failed-job costs alongside quality. This does not prove that the provider charged the right rate.
- 1 means invalid data, conflicting records or control totals. Do not act on this batch.
- 2 means incomplete matching. Investigate orphan charges and missing attempts. Per-delivery and failed-job costs are withheld until the gap closes.

A duplicated event is not evidence of duplicate billing. Failed jobs can incur legitimate costs. This check flags work to investigate and cannot determine avoidable spend or authorize refunds.

[Give private feedback](mailto:hello@vyldor.com?subject=Job%20cost%20test) after trying one batch. Did you have a stable ID for each billed attempt? Which connection was hard to make? We do not need your data.
