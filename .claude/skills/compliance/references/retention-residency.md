# Retention, erasure and location

Dates and periods below were summarised on 2027-01-01. Confirm them at the source.

## Keep or erase?
For each dataset record the longest duty to keep, the purpose end, and the resulting date. When the purpose ends but a duty to keep remains, move the data to restricted storage and stop using it for anything else.

- **DPDP, as reported by law firms:** personal data, traffic data and processing logs are kept for at least one year for stated government purposes, even where the purpose has ended. Certain very large e-commerce, gaming and social media services erase after three years of inactivity, with a notice at least 48 hours before. Sources differ on details, so have the responsible role confirm against the Gazette.
- **GDPR:** no fixed period. You must be able to justify yours. Requests are normally answered within one month.
- **PCI DSS:** keep card data only as long as a documented need lasts.

## Erasing one person
1. Verify the request, find all their keys, including old and merged ones, and check for a duty to keep.
2. Record the request by an internal ID, not by the personal details being erased.
3. Erase in dependency order: raw files, cleaned tables, history, marts, extracts, search and vector indexes, ML sets, processors.
4. Remove old versions: in table formats with time travel, the data remains until snapshots expire and files are rewritten.
5. Backups: let them expire on a stated schedule, and apply the erasure list again after any restore.
6. Prove it: count remaining rows by key in each system, and keep the result without personal data.

Test this regularly with a made-up person. Running it on real data needs the user's approval.

**Destroying the key instead of the data** works when each person or dataset has its own key. NIST SP 800-88 Rev. 2 and its FAQ ask for no earlier storage in plain text, at least 128-bit strength, and permanent destruction of every copy of the key, including wrapping keys. Any decrypted copy downstream must be erased separately. In the cloud, check that key destruction can be proven and how long the provider's waiting period is.

## Location
- Write down what must stay where, and whether the rule covers storage, processing or access.
- **RBI payment data:** stored only in India. Processing abroad is allowed if the data is deleted there and brought back within one business day or 24 hours, whichever is earlier. The domestic part of a cross-border transaction may also be copied abroad.
- **DPDP:** isn't a general duty to keep data in India. The government may restrict countries, or certain data of Significant Data Fiduciaries. Choosing an Indian region can be sensible without being required.
- **GDPR:** data may leave with a valid mechanism. Remote access from outside counts as a transfer.

Enforce it with an organisation policy that limits regions, not only with settings per resource. Check replicas, backups, logs, query results, temporary files, monitoring, support access, and every SaaS or AI service.
