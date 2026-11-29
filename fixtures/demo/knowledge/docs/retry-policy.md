# Job retry policy

The synthetic queue uses exponential backoff before retrying a failed job.
This example caps the delay at 30 seconds so retries remain responsive.

`source/src/queue.py` runs submitted callables in FIFO order. A failed attempt
waits using `retry_delay` and rejoins the queue. The default limit is three
attempts, including the first call. A failure on the last attempt propagates to
the caller. The caller supplies the waiting function, so tests can record delays
without sleeping. This synchronous example keeps jobs in memory.
