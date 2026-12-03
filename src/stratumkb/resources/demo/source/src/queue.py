"""Small synchronous job queue demonstrating a retry policy."""

from collections import deque
from retry import retry_delay


class JobQueue:
    def __init__(self, max_attempts=3):
        if max_attempts < 1:
            raise ValueError('max_attempts must be positive')
        self.max_attempts = max_attempts
        self.pending = deque()

    def submit(self, job):
        self.pending.append((job, 0))

    def run_one(self, wait):
        """Run one attempt; callers supply the waiting function for retries.

        Return False when empty. Exceptions from the final attempt propagate.
        """
        if not self.pending:
            return False
        job, attempt = self.pending.popleft()
        try:
            job()
        except Exception:
            if attempt + 1 >= self.max_attempts:
                raise
            wait(retry_delay(attempt))
            self.pending.append((job, attempt + 1))
        return True
