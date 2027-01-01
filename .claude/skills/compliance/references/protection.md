# Classes and protection

## How classes relate to rules
| Class | Includes | Extra rules |
| --- | --- | --- |
| `personal` | Names, contacts, online IDs, location, and pseudonymised records | DPDP, GDPR, UK, CCPA |
| `restricted`: special | Health, biometrics, religion, ethnicity, sexuality, political views | GDPR Article 9; CCPA sensitive data. The DPDP Act has no separate sensitive class, so protect by risk. |
| `restricted`: US health | The 18 HIPAA identifiers linked to health information | HIPAA |
| `restricted`: card | Full card number, and with it name and expiry | PCI DSS |
| Never stored | Security code, full track data and PIN after authorisation | PCI DSS |
| `restricted`: official ID | National ID, passport, tax number | National rules; collect only if required |

"CDE" means cardholder data environment in PCI DSS, but critical data element in data management. Write it out.

## Which technique
| Need | Use | Know that |
| --- | --- | --- |
| Nobody needs the value | Drop it | The only complete protection |
| Join or count without seeing it | Keyed hash (HMAC-SHA-256) with the key in a secrets manager | Still personal data. Changing the key breaks joins. |
| Get the value back in approved cases | Token with a separate vault | The vault becomes the most sensitive system |
| Keep the length and format for old systems | Format-preserving encryption, FF1 only | NIST dropped FF3 from its latest draft after an attack affecting FF3 and FF3-1. Small value ranges are weak. Revision 1 was still a draft when checked. |
| Show part of it to some roles | Dynamic masking | The value is still stored, and can leak through filters, joins and exports |
| Publish totals | Aggregation with a minimum group size | Several overlapping totals can reveal one person |
| Share detail outside | Measured de-identification: k-anonymity with l-diversity or t-closeness, or differential privacy | Needs an expert and a test of re-identification risk |
| Test and development | Synthetic data | Check that it contains no copied rare records |

A plain hash (MD5, SHA-256) of a phone number, email or ID isn't protection, because every possible value can be tried. Pseudonymised data generally remains personal data for whoever can link it back.

## By layer
| Layer | Default |
| --- | --- |
| Raw | Encrypted, very few readers, short retention, unneeded columns never loaded |
| Cleaned | Tokens or keyed hashes replace direct identifiers; the lookup is kept apart |
| Marts | No direct identifiers unless the purpose needs them, then masked by role |
| ML | No direct identifiers; purpose approved; members can be removed on request |
| Logs, quarantine, docs | No sensitive values |

Useful references: NIST SP 800-122 for impact levels, ISO/IEC 20889 for de-identification terms, NIST SP 800-188 for release methods, ISO/IEC 29100 and 29151 for principles, DAMA-DMBOK for data management. These guide design; they aren't duties unless a contract says so.
