# Governance techniques

- Apply access rules and encryption when data first lands, not once it reaches the marts.
- Prefer the warehouse's own row policies, column policies and dynamic masking, driven by tags, so that one rule covers many tables. Masked columns can still leak through joins, filters and extracts, so test those too.
- Treat automatic detection of personal data as a suggestion, and have the owner confirm it.
- Rotate secrets on a schedule and use TLS 1.2 or later.
- Classify columns when they arrive: public, internal, personal, restricted. Don't load personal data nobody needs.
- Mask or tokenise personal data before the analytics layer. A plain hash of an email or phone number can be reversed by guessing, so use a keyed hash or a token.
- Grant access to roles, not people. Each pipeline has its own service identity, with read on its sources and write on its own schemas only.
- Keep secrets in a secrets manager and prefer short-lived or key-pair sign-in. If one is exposed, rotate it; deleting the commit isn't enough.
- Deletion requests must reach raw files, snapshots, backups, extracts and ML training sets. Time travel keeps deleted rows until it expires.
- Keep data in its required region, including backups, logs, temporary files and outside services.
- Encrypt at rest and in transit. Check whether customer-managed keys are required before creating storage, since changing later can mean rewriting data.
- Set retention for each layer and enforce it with a job.
- Don't copy production personal data to development. Use synthetic or masked data.
- Record an owner, a description and lineage for every published table.
- Laws and contract terms vary: raise the question with the user instead of giving a legal conclusion.
