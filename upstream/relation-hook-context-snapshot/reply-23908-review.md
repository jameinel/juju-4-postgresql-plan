Thanks for the work, Simon. Adding a revision addresses the issue where
reverting to an earlier value can suppress a hook. I did hit the missing-hook
symptom in the wild. It still bothers me a little that we can record "ran the
hook because of A" when the hook actually read B. But as long as the affected
charms get another chance to act on the current content and converge, I'm okay
with that.

I investigated some other possibilities, but they have their own edge cases.
For example, if we only record what was read for the triggering databag, a
`foo-relation-changed` hook can still read and cache `bar`'s data before `bar`'s
own hook runs. If `bar` then reverts to its last acknowledged value, its hook
may never run. Revisions seem to handle both cases better than just fixing
the recorded hash.

A few other issues came up while I was looking at this. I'd treat them as
follow-ups or known limitations, not blockers:

- **Hash serialization (follow-up):** Both hash writers concatenate keys and
  values with spaces. `{"x":"one y two"}` and `{"x":"one","y":"two"}` produce
  identical input to SHA-256, so a real change can still look like a no-op.
  This predates the PR; I'd fix the encoding separately.
- **Empty cross-model application databags (follow-up):** Clearing the final
  key can leave old keys on the receiving side. `application-settings`
  omits empty maps on the wire, and the receiving state code treats an empty
  map as no update. This also predates the PR. A separate fix should keep
  "no update" distinct from "clear the bag" end to end.
- **4.0 → 4.1 migration (known edge case):** `SetSettingsSequences` seeds
  from the current bag versions, but a unit can import an older hash-derived
  acknowledgment that's numerically higher. If a new write gets that exact
  number before the unit catches up, the resolver can skip the hook. I
  verified that real legacy hashes can produce consecutive versions, but
  haven't reproduced the full timing. This needs both a numeric coincidence
  and a write at just the right point after migration, so I wouldn't require
  a fix here. We might want a comment by the seed, since this would be
  extremely hard to debug in the wild. One option would be to allocate new
  revisions outside the legacy hash range: below `0x3030303030303030` (with
  `0` still reserved) or above `0x6666666666666666`. Seeding from the hash
  gives us large numbers anyway, though it would have been nice to keep the
  new revisions easy to read (say, under 1,000).
