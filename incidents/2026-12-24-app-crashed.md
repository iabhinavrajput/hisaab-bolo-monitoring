# One copy of the app crashed

**Practised on purpose** on 24 December 2026 in `hisaab-local`, with 20 requests per second. Repeat it with `scripts/break.py crash`. The program is ended at once, without the chance to finish its requests.

**What visitors noticed:** almost nothing. 1 of 901 requests failed, 0.8 s after the crash. No entry was lost: 181 confirmed, 181 in the database.

| Time | What happened |
|---|---|
| 0 s | One of two copies is killed |
| 0.8 s | The only failed request |
| 4 s | Kubernetes has started it again, two copies are ready |

**No alert, and that is right:** the other copy did the work, and one failure in 901 is inside the error budget. `HisaabRestarting` speaks up when it happens three times in ten minutes.

**What went well:** two copies. With one, all visitors would have waited for the restart.

**What follows:** nothing. A request that is being answered at the moment of a crash cannot be saved by the server; the app on the phone can ask again.

For comparison, a pod that is *deleted* gets the time to finish: 0 of 901 requests failed.
