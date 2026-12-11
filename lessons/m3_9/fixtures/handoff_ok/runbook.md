# Runbook
## Symptoms
Weekly quality score falls below 90 percent, p95 response time exceeds 6 seconds, or the daily spend alert fires.
## Diagnosis
Check the trace for the failing scenarios, the cache hit rate, and whether the model identifier changed in the last release.
## Action
Pin the previous model version, re-run the fixed reviewed set, and stop new money-moving actions until the score recovers.
## Escalate
Page the Head of Platform; if unresolved in 60 minutes, inform the Operations director.
