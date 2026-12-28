# Which voice assistant is using up its monthly budget?

## Watch minutes across firms

If one assistant serves exactly one firm and all have the same allowance, try the [minute comparison](https://vyldor.github.io/voice-ai-margin/#uk-firms). For example, £49 net of refunds, no other costs and £0.10 per minute give 490 minutes at break-even. For a 30% target use 343. Subtract other direct expenses from your monthly cost allowance before dividing by the per-minute rate. Round down. Use the same currency throughout.

With VAPI_PRIVATE_KEY already in the server environment, start the [one-file monitor](START.md).

```sh
python3 -I vyldor.pyz --minutes 343
```

Add `--once` to print one local report or `--demo` for a fictional offline example. Every 15 minutes, this mode requests the sum and count of minutesUsed and the call count. It compares grouped totals with overall totals. Missing data or inconsistent totals pause the calculation. Results cover the UTC calendar month to date. The first report and changes in alert status (80% and 100%) appear in local logs. Email is optional and omits assistant IDs. Values are displayed to two decimal places. No calls are blocked.

This is a usage check. Confirm how minutes match the provider bill before using them to price a plan. The same assistant shared by several firms cannot identify a single account. Different plans or several assistants per customer require a separate mapping. Never send us keys, call records or customer identifiers.

## No budget required

Run `python3 -I vyldor.pyz --provider vapi` from the [release](START.md) on a server with VAPI_PRIVATE_KEY set. Try `--demo` offline first. No additional services or accounts required.

Once an hour we compare the 24 hours ending at the last full UTC hour against the preceding seven days divided by seven. A change must reach both $5 per day and 50% over the baseline for that assistant. With no earlier calls, $5 triggers a new activity notice. These are pilot defaults. The provider may revise costs, and weekday patterns or little history can produce false alarms. An incomplete or inconsistent response returns UNAVAILABLE. A steady high bill will not trigger this mode.

For example, 70 calls costing $70 over a week imply $10 per day. If five calls cost $20 today, lower volume accounts for −$5 and higher average cost accounts for +$15. The net increase is $10. Review duration, providers and routing before drawing conclusions. A change in the affected assistants or the dominant driver triggers an update. Amount changes alone do not repeat the alert.

## Fixed monthly budget

With a private Vapi key already in your server environment as VAPI_PRIVATE_KEY, start this worker from a trusted copy under Python 3.11+. Set the monthly USD ceiling **per assistant**, for example $49.

```sh
python3 -EBs voice_watch.py --watch --budget 49
```

It queries [Vapi Analytics](https://docs.vapi.ai/api-reference/analytics/get) every 15 minutes while running. Keep the process under your own service manager. To check once omit --watch. Stop with Ctrl+C. **Try the offline fixture first** with `python3 -EBs voice_watch.py --demo`. Network tests use simulated responses. This preview still needs verification on a live Vapi account.

- In cost modes, only aggregate call count, count of priced calls and sum of reported cost are requested. The script sends a POST to /analytics with a fixed set of queries. It never requests recordings, transcripts or phone numbers. No data goes to Vyldor.
- The script checks the current UTC calendar month. It compares grouped totals to an overall query. Missing prices, unattributed activity, duplicate groups or mismatches pause reporting until the data reconciles. Both queries use Vapi data and cannot detect charges omitted from both.
- Standard output reports on startup, at month rollover and whenever the set of flagged assistants or alert levels changes. It includes IDs of affected assistants. Keep those logs private. PACE projects a budget overrun at the same rate after the first 24 hours, NEAR starts at 80%, LIMIT starts at 100%. These are notifications only. No settings change.
- Optional `--email finance@example.org` sends the total and alert count without IDs via a configured local /usr/sbin/sendmail. Use an approved internal address and verify the first delivery. Alerts require a running process and working mail or log forwarding.
- The key has broader permissions than this script uses. Inject it from your own secret manager on a trusted server. Never paste it in chat or check it into source control.

A shared assistant is not a customer. Use this check only when the same ceiling makes sense for the assistants in scope. Extra carrier fees or provider invoices can be missing. Set the ceiling after allowing for these costs. For different prices by account, use the [reconciled monthly report](MONITOR.md).

[What would make this useful for your team?](mailto:hello@vyldor.com?subject=Vapi%20pilot) A short note about alert accuracy or setup friction helps. Please leave out identifiers, invoices, and credentials.
