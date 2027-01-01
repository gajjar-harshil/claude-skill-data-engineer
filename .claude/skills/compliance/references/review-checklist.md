# Code review checklist

Check only controls in the register. Report each miss with file, line and control number.

| Check | Fails when | Control |
| --- | --- | --- |
| New columns | Missing from the governance register | C01 |
| Purpose | Data is used for a purpose that isn't recorded, including ML | C02 |
| Consent | Consent is the basis, but withdrawn or expired consent isn't filtered out. A consent column on every table isn't needed; a reliable join is. | C02 |
| Minimisation | `SELECT *` into a shared layer, or unused sensitive columns | C03 |
| Keys | Keys or hashing secrets in code, or the same key in all environments | C04 |
| Protection | Sensitive values visible in marts, or hashed without a key | C05 |
| Access | Grants to everyone, to people instead of roles, or write where read is enough | C06 |
| Logs | Sensitive values in logs, errors, quarantine or test data | C07 |
| Retention | A new table without a period, or a clean-up job that doesn't cover it | C08 |
| Erasure | A new copy that the erasure procedure doesn't reach | C09 |
| Location | A resource, backup or vendor outside the allowed regions | C12, C13 |
| Vendors | Data sent to a service that isn't on the list, including AI services | C15 |
| Card data | A security code stored, or a full number shown or logged | C20 |
| Lineage | Origin lost, for example through a manual file | C22 |

Major cloud object stores now encrypt at rest by default. So the useful questions are usually who controls the key, who can read, and whether public access is blocked.
