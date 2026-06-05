# Benchmark Results

## Group Title Update Timing Test

Date:
2026-06-04

Environment:

- Android
- Termux
- instagrapi 2.8.2

Configuration:

- Base Delay: 0.1s
- Jitter: ±30%
- Sequential execution

Results:

Fastest Request:
1.6317s

Slowest Request:
2.3796s

Typical Request:
1.7s - 1.9s

Average Cycle:
~1.9s

Observations:

- Script delay is not the bottleneck.
- Request latency dominates total execution time.
- Reducing delay below 1 second provides minimal throughput improvement.
- Endpoint behavior appears server-limited.

Conclusion:

Group title updates are currently limited primarily by endpoint response time rather than client-side delay configuration.
