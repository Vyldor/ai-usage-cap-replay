# Which voice assistant is using up its monthly budget?

With a private Vapi key already in your server environment as VAPI_PRIVATE_KEY, start this worker from a trusted copy under Python 3.11+. Set the monthly USD ceiling **per assistant**, for example $49.

```sh
python3 -EBs voice_watch.py --watch --budget 49
```

It queries [Vapi Analytics](https://docs.vapi.ai/api-reference/analytics/get) every 15 minutes while running. Keep the process under your own service manager. To check once omit --watch. Stop with Ctrl+C. **Try the offline fixture first** with `python3 -EBs voice_watch.py --demo`. Network tests use simulated responses. This preview still needs verification on a live Vapi account.

- Only aggregate call count, count of priced calls and sum of reported cost are requested. The script sends a POST to /analytics with a fixed set of queries. It never requests recordings, transcripts or phone numbers. No data goes to Vyldor.
- The script checks the current UTC calendar month. It compares grouped totals to an overall query. Missing prices, unattributed activity, duplicate groups or mismatches pause reporting until the data reconciles. Both queries use Vapi data and cannot detect charges omitted from both.
- Standard output reports on startup, at month rollover and whenever the set of flagged assistants or alert levels changes. It includes IDs of affected assistants. Keep those logs private. PACE projects a budget overrun at the same rate after the first 24 hours, NEAR starts at 80%, LIMIT starts at 100%. These are notifications only. No settings change.
- Optional `--email finance@example.org` sends the total and alert count without IDs via a configured local /usr/sbin/sendmail. Use an approved internal address and verify the first delivery. Alerts require a running process and working mail or log forwarding.
- The key has broader permissions than this script uses. Inject it from your own secret manager on a trusted server. Never paste it in chat or check it into source control.

A shared assistant is not a customer. Use this check only when the same ceiling makes sense for the assistants in scope. Extra carrier fees or provider invoices can be missing. Set the ceiling after allowing for these costs. For different prices by account, use the [reconciled monthly report](MONITOR.md).

[What would make this useful for your team?](mailto:hello@vyldor.com?subject=Vapi%20pilot) A short note about alert accuracy or setup friction helps. Please leave out identifiers, invoices, and credentials.
