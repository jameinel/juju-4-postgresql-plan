Moving this write off the login path made a substantial difference in the
4x4 workload on three dqlite voters. I ran 16 `juju status` readers and
16 application `juju config` writers, capped at one call/s per writer.
Each variant ran twice for 60s in opposite orders, with SQL tracing off.
All runs converged.

| Build | Status calls/s | Status p95 (s) | Config writes/s | Config p95 (s) | Mean `Admin.Login` (ms) | Retryable controller DB error events |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Unpatched (merge base) | 10.70–12.58 | 2.873–3.328 | 10.25–11.27 | 3.065–3.393 | 800–917 | 15,185–16,404 |
| 1s | 63.77–69.10 | 0.384–0.425 | 15.20–15.35 | 1.003–1.271 | 24–27 | 103–128 |
| **5s** | 64.77–67.45 | 0.414–0.420 | 15.02–15.23 | 1.196–1.308 | 25–26 | 1–13 |
| 10s | 66.43–67.53 | 0.389–0.403 | 14.77–14.78 | 1.389–1.545 | 25–26 | 2–3 |

This shows both that we got a lot faster, but also we removed a lot of
"retry" load from the controller. Dropping from 16k errors to 100 errors
even if we went with the 1s batch time would be a big win. So clearly getting
it out of the hot path, and getting it into *some* sort of batching is big.

There is a comment about the "updater interface" that needs correcting: success
means queued, not persisted, and an unflushed `last-connection` update can be
lost on restart.

I agree with [Pedram's snapshot suggestion](https://github.com/juju/juju/pull/24140#discussion_r4931334153).
The batch API can return only an error. On success, including no-ops for
missing users or models, evict only entries that still match the snapshot.
On error, keep them. A newer event should survive either kind of success.

Could we also bound the database work to the requested pairs? The independent
model and user `IN` lists can read much more history than the batch needs
(100 requested pairs loaded 10,000 rows in a SQLite probe). They can also
exceed SQLite's bind limit, leaving the worker retrying an oversized batch.
Any replacement should preserve monotonic updates, including when a stored
timestamp was imported with a non-UTC offset.

Evaluated whether using a stable user UUID rather than resolving the name at
flush time.  If a user is removed and the name is reused before the flush, the
timestamp can be assigned to the replacement. Password and local macaroon auth
already have the UUID; carrying it in the internal auth result needs no extra
local lookup or wire change. First-time external users need separate handling
because their local record may not exist until after authorization. I think
this is worth the effort, as it makes things more consistent, but I wouldn't
bend over backwards for this one. Users change infrequently, reusing a name for
an existing user has come up maybe 2 times in the life of juju (and it was
always to work around some other bug).

I evaluated the batch times. I think 1s would be ok, it still does a lot of
good, but I think my benchmarking shows 5s is a good default. Status latency
was close across 1s, 5s, and 10s, both with and without config writers. The 1s
interval saw more retryable controller DB errors under mixed load.  The 10s
interval didn't materially improve status latency and lets `last-connection`
lag longer. A separate light-load replay confirmed that 1s generated more write
transactions than 10s, but the earlier twofold latency gap didn't recur, with
SQL tracing on or off.

I do wonder if we should expose the flush interval as a bounded controller
setting so operators can tune it without changing binaries? A live change
should reset the timer without discarding pending logins.

I'd keep the per-transaction batch cap internal: commit and acknowledge small
chunks so a large backlog can make progress without one huge transaction. We
could introduce a batch that uses "when was the first pending update for this
user". That avoids starving a write that never happens if a single user is very
busy, while still meaning that we will tend to write out people who were active
a while ago, and are less likely to have a current update that is replacing the
other work. The actual performance testing that I did wasn't enough users to
matter. I don't think we have controllers with 100s of users, so likely this
isn't worth the squeeze at this point.

I have some concerns about how would we discover if the new batch processing became a
bottleneck. The database metrics can show contention (number of retryable
errors), but can't attribute it to this worker. There are some spans if we
start looking at tracing, and there are slow query logs. But it does seem
like workers like this are going to be hard to pinpoint. Pending count, oldest pending
age, flush duration, and flush failures would let operators tell whether
changing the interval helped.

The auth, controller wiring, worker, and persistence changes explain most of
the patch. I'd split out the model import rename since it isn't needed to
deliver batching.
