# One file, no package install

[Download vyldor.pyz](https://github.com/Vyldor/ai-usage-cap-replay/releases/download/v0.8.0/vyldor.pyz) from the release. Use Python 3.11+ in a trusted server environment. To inspect or build the file yourself, run `python3 package_watch.py` from the source directory in a clean checkout.

**Paid per call but billed per minute?** Use [Vapi minute alerts](VAPI.md) with `python3 -I vyldor.pyz --minutes 490`. Replace 490 with your own monthly review threshold per assistant. Add `--demo` for offline sample data.

**No budget yet?** If VAPI_PRIVATE_KEY is already set, run `python3 -I vyldor.pyz --provider vapi` for hourly checks against recent history. Add `--once` for a single reading. This mode reports increases and likely drivers, without enforcing limits.

1. Try `python3 -I vyldor.pyz --demo` offline. Add `--provider vapi` for the assistant example.
2. On the server with an existing OPENROUTER_API_KEY or VAPI_PRIVATE_KEY, run `python3 -I vyldor.pyz --once --budget 49`. Replace 49 with your monthly USD ceiling **per key or per assistant**. For an OpenRouter key with a monthly cap, omit the budget to follow its cap and external usage setting. If both keys exist, specify `--provider vapi` or `--provider openrouter`. Never send credentials to Vyldor.
3. Remove `--once` to poll every 15 minutes in budget mode. Keep it running with your process manager and enable restart on failure. Alerts appear on standard output on startup and state changes. Add `--email ops@example.org` only with local sendmail configured and permission to send usage totals to that mailbox. Confirm the startup notice arrives. If the process stops, so do alerts. Restarting resets notification history.

Read [Vapi](VAPI.md) and [OpenRouter](WATCH.md) for what counts. This checks spend, not invoices or profit. It cannot stop charges. No monitoring starts on download.
