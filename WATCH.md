# Watch one OpenRouter budget

Download the [release](https://github.com/Vyldor/ai-usage-cap-replay/releases/tag/v0.4.0) and extract it. You only need watch.py and Python 3.11+. This preview has offline and mocked API tests. A real-key pilot is still needed.

**No key?** Run `python3 -I watch.py --demo`. A fictional $100 budget is on pace to reach $125.

**Already using OpenRouter?** Start the following alongside the application in an environment that already provides its standard OPENROUTER_API_KEY. Keep the key in your own secret manager. Never enter it in a chat, a report or the command line.

```sh
python3 -I watch.py --watch
```

If that key has a positive monthly limit, the process reads it and follows its setting for including estimated external provider usage. Otherwise add `--budget 100` for a local $100 monthly target including estimated external usage. Choose your own target. This changes no provider setting. A single shared key only gives you a combined total.

The process checks every 15 minutes while running. Keep it running through your existing service manager. Stop with Ctrl+C. Omit --watch to check once. Status is printed on startup, at UTC month rollover and on changes. Restarting clears the last alert state.

- **PACE** projects an overrun from the calendar month average after at least 24 hours. Irregular traffic can make this inaccurate.
- **NEAR** means at least 80% used. **LIMIT** means at least 100%. These override PACE.
- **UNAVAILABLE** means missing or unusable data. Verify the key and monthly limit. The next check retries automatically.

For optional mail alerts, append `--email finance@example.org` with an approved internal address on a server with working /usr/sbin/sendmail. This includes the dollar figures. Check receipt of the initial message. Without mail, route stdout through your existing private log alerts. The monitor cannot alert if the process is stopped.

## Data boundary

Only [GET /api/v1/key](https://openrouter.ai/docs/api/api-reference/api-keys/get-current-key) goes to OpenRouter, using the existing standard key. The script does not use a management key, generate tokens, change a cap or send any data to Vyldor. It does not read prompts. A standard inference key may carry spending privileges, so run locally only on trusted infrastructure. Never share keys or server logs. Keep financial output private.

[Monthly usage fields](https://openrouter.ai/docs/cookbook/administration/analytics-cost-control) are calendar-month UTC amounts. Third-party provider costs are estimates and may differ from invoices. Budget checks do not replace reconciliation or enforce a hard limit. Metering delays and the polling interval can affect detection.

[Did the first check work?](mailto:hello@vyldor.com?subject=OpenRouter%20pilot) A yes or no and the most confusing step are enough. Please leave out all secrets and numbers.
