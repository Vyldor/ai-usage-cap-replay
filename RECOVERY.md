# Revenue Recovery · Vapi and Stripe

[Check a single account in the browser](https://vyldor.github.io/voice-ai-margin/recovery.html) · [Download the local monitor](https://github.com/Vyldor/ai-usage-cap-replay/releases/download/v0.9.1/Vyldor-Recovery.zip)

Check one closed calendar month across many customers. Compare minutes above the allowance with quantities on Stripe invoices. See which accounts cost more in Vapi than the combined base and usage lines. No automatic charges, refunds, routing changes or service blocks.

### Check one invoice before connecting

[Follow the pooled minutes example](https://www.vyldor.com/voice-ai-billing) or [open the calculator](https://www.vyldor.com/minutes?from=voicegithub) and select **Try an example**. With 725 minutes used, 500 included and 25 waived, there are 200 extra minutes. If 100 have been invoiced at $0.20 per minute, review a possible $20 difference. Check the agreed rounding rule and any credits before acting.

### Check a closed month without installing software

[Open Revenue Recovery](https://www.vyldor.com/app/recovery), review the data requirements and choose **Connect**. Approve Stripe and Vapi US separately. The web app checks the previous UTC calendar month. Access lasts up to one hour. Only connect eligible workspaces whose results exclude personal details, messages and sensitive data.

**Does rounding explain the difference?** Two calls lasting 20 minutes 15 seconds and 14 minutes 45 seconds add up to 35 minutes. Rounding each call up first gives 21 + 15 = 36. With 25 shared included minutes, the invoice should show either 10 or 11 extra minutes, depending on the contract.

The web app compares both calculations. When the amounts differ, the customer stays out of the potential shortfall total until the rule is known. Select **Match a plan → Call duration** or use optional Stripe invoice metadata `vyldor_rounding` with `elapsed` or `minute` alongside the matching fields below. Other increments or minimum call charges need separate review.

If you compared your own month, use **Send feedback by email** in the report. Tell us which rule you use and whether the result matched. Omit customer information, amounts, keys and invoices.

### What you get before matching a plan

After Vapi returns a complete month of calls, the web report calculates cost per call, cost per elapsed minute and the difference between elapsed minutes and rounding up each call. If multiple assistants incurred costs, it identifies the largest contributor. These figures use Vapi costs only.

The two sources load independently. A failed read does not contribute stale figures to a comparison. The following checks need no customer mapping.

- **Overdue balances.** Stripe live USD invoices must be open, sent for manual payment, have an explicit past due date and have a positive remaining amount. Vyldor sums balances for invoices created from 32 days before the last UTC month began through the scan time. The three largest balances appear first. The list excludes automatic collection and older invoices. Verify pending payments in Stripe. Vyldor sends no reminders and does not add these balances to potential shortfalls.
- **What changed in call costs.** The last seven UTC days of the previous month are compared with the seven before them using call creation time. Both windows must have calls and positive total duration. Starting with the earlier cost, Vyldor substitutes the later call count, then the later average duration, then the later effective cost per minute. Each step is rounded to cents before subtraction. This explains the arithmetic. A change in the mix of calls can move the effective rate even when the vendor price stays the same.

For a faster check without contract terms, each relevant finalized open or paid USD invoice can identify the same dedicated assistant or pool in `vapi_assistant_id` on the invoice. The report can then subtract Vapi costs from invoice lines after the late-invoice waiting period. It skips ambiguous assignments and test invoices. This figure includes outstanding invoices and excludes other operating costs. It cannot establish profit or missed overages. For an overage check, use the terms below.

### Reuse one plan across months in the web app

If your billing system already sets Stripe subscription metadata, set the six fields in the table below the local setup instructions once, omitting `vyldor_month` (seven rows including the month). Set `vyldor_rounding` when you know the rule. Use a dedicated assistant or a comma-separated pool for one customer. No invoice edits are needed each month.

On Connect, Vyldor uses the [subscription snapshot on the finalized invoice](https://docs.stripe.com/api/invoices/object) for an open or paid USD invoice. The base line must belong to that subscription, cover the previous UTC calendar month and have quantity one. A month tag, if present, must match. Updating a subscription today won't change older snapshots. Review missing matches in the report. Conflicting terms require review before using the result.

This shortcut applies only to the web app. It does not renew access or change invoices.

### Local monitor v0.9.1 · elapsed time only

The following setup and calculation rules apply to the downloadable monitor.

1. Unzip on a trusted machine with Python 3.11+. On macOS open **Vyldor Recovery.command**. It creates a private environment and installs the Stripe Python SDK from PyPI. For other platforms create a virtual environment, install `stripe==17.2.0` and run `python recovery_app.py`.
2. Provide a [restricted Stripe key](https://docs.stripe.com/keys) with read access to invoices and a [Vapi private key](https://docs.vapi.ai/api-reference/analytics/get) at the hidden terminal prompts or through your secret manager as STRIPE_RESTRICTED_KEY and VAPI_PRIVATE_KEY. Use an isolated Vapi workspace for Stripe test data. Never share keys in chat or email. The app keeps them in process memory. Rotate them at the provider if exposed.
3. Choose **Connect accounts**. Select one Stripe customer and all their dedicated Vapi assistants. Select the monthly base and per-minute prices from recent invoice lines. Confirm the rate, included minutes, any additional waived minutes and the last month with identical terms. If a price is missing, a contract changed or exemptions vary, leave that account out. Repeat for other customers.
4. Choose **Save and check**. Use **Check now** any time. Keep the process running for checks every six hours. The browser refreshes reports while open. Reopening with the same keys reloads the mapping. If keys rotate, confirm mappings again. Close the terminal process to stop the server. No cloud account is created.

For unattended runs schedule `python recovery_app.py --once` with the same environment after setup. Standard output contains private JSON with customer and invoice IDs. Exit 2 indicates held accounts, 1 an unavailable scan. Keep logs private. Check coverage even on exit 0. Local mappings and latest successful results are under ~/.config/vyldor/recovery, scoped to the supplied pair of keys. Check the timestamp before using a saved report.

### Coverage

Use only with fixed USD per-minute overages on **aggregate Vapi minutes**, dedicated assistants and one non-prorated monthly base line per customer. A shared allowance can cover several assistants. Extra free minutes are a fixed waiver per month for the selected term. Avoid overlapping plans, per-call rounding, varying grace, external billing and negotiated credits. Confirm assistant assignments held for the entire month.

The check starts two days after the UTC month closes. It requests Vapi grouped and control totals for minutes and cost, plus the current cost pace. Stripe invoices created from 32 days before that month through the check are paginated per customer. Only exact month line periods are compared (next midnight or last second). Include draft lines, exclude void invoices. Unknown adjustments, discounts, credits and mismatched periods can hold an account. Discovery lists up to 3,000 invoices and their embedded prices, reconciliation reads up to 500 invoices per customer and 5,000 lines each. Prices never invoiced may be absent from setup.

A shortfall is the positive difference in overage minutes times the contract rate, rounded half up to cents. Review against late usage, refunds, exceptions and other billing channels before acting. Draft differences and possible excess charges are shown separately. Gross invoice lines include outstanding invoices. Vapi costs may exclude outside providers. Current pace extrapolates month-to-date cost after three days against the previous base fee, before overage revenue. This is a risk indicator. No amount is a claim of cash collected or saved.

[Stripe line items](https://docs.stripe.com/api/invoice-line-item/object) · [Vapi Analytics](https://docs.vapi.ai/api-reference/analytics/get)

Feedback welcome at hello@vyldor.com. A note about whether the result matched your own records is enough. Do not send customer records or secrets.

### One-click mode for existing integrations

On a fresh setup choose **Check tagged Stripe invoices** instead of selecting accounts manually. This mode requires your billing system to supply the following metadata on at least one non-void invoice per customer for each closed calendar month.

| Invoice metadata | Example |
|---|---|
| vyldor_month | 2026-11 |
| vapi_assistant_id | assistant-a,assistant-b |
| vyldor_base | price_Base |
| vyldor_extra | price_Usage |
| vyldor_included | 500 |
| vyldor_grace | 25 |
| vyldor_cents | 20 |

The app reads the tags again on every scan and never writes to Stripe. Untagged customers are outside this mode. Verify the count and minutes outside the check. Conflicting terms or reuse of an assistant across customers stop the scan. Use one workspace per key pair. To switch modes, stop the app and back up and remove only its local plans.json file. Use the same keys to reopen.

### Optional vendor and quality checks

Set VYLDOR_EVIDENCE_DB to a trusted local SQLite file populated using [evidence.sql](evidence.sql). These additional checks run alongside each invoice scan.

* Supply a closed vendor statement and independent, deduplicated usage costs for exactly the same scope in USD microdollars, excluding taxes or credits on both sides. A positive difference means the statement is higher. Missing records or a mismatched event count pause the comparison.
* For every evaluated alternative, include the same representative jobs and a consistent baseline. Include retry, fallback and review costs. Use independently scored pass flags (0 or 1), measured latencies and the contractual deadline per job. A candidate qualifies for review when at least 100 matched jobs all pass, all meet their deadline and total cost is lower. The difference applies only to those jobs. A missing job across all candidates cannot be detected. No model or route changes automatically.
