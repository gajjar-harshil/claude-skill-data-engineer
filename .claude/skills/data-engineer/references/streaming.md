# Streaming

Use streaming only if someone acts on the data within minutes. Otherwise a frequent micro-batch is cheaper and easier to run.

- **Delivery:** assume at-least-once. Exactly-once holds only inside the engine and a transactional or idempotent sink, so give each event an ID and make the sink upsert.
- **Ordering:** guaranteed only within a partition. Choose the key by what must stay ordered, and check it for skew. Adding partitions changes key placement.
- **Time:** aggregate on event time with a watermark. Agree what happens to later events: drop and count them, or send them to a side output.
- **State:** set a TTL or window on every stateful operation, or state grows without limit.
- **Checkpoints:** one durable location per query. Some code changes make an old checkpoint unusable; plan the restart before deploying.
- **Bad messages:** send them to a dead-letter topic with the error and original offset. One bad message must not block a partition.
- **Schemas:** use a registry with compatibility checks. Add optional fields; never reuse a field name or number.
- **Replay:** retention must be longer than your worst outage, or raw events must also land in storage.
- **Monitor:** consumer lag in time, watermark delay, state size, checkpoint duration and dead-letter rate.
- **Small files:** streaming sinks create many. Schedule compaction.
