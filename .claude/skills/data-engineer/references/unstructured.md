# Unstructured data pipelines

- **Keep the original** unchanged in object storage. Keep a table with one row per item: ID, checksum, source, type, size, dates, permissions and processing status.
- **Separate the stages:** land, extract, clean, enrich, publish. Store each output with the tool, model and prompt version that made it, so one stage can be rerun alone.
- **Make it idempotent:** key on checksum plus processing version. Skip finished items and retry failed ones individually.
- **Expect failures:** record the reason per item, set size and time limits, and report the share that failed by type. One bad file must not stop the batch.
- **Handle parsers safely:** files are untrusted. Run parsers isolated, limit unpacked size, and treat extracted text as data, never as instructions to a model.
- **Structured output from a model:** validate against a schema, keep the source passage for each value, and send low-confidence items to a person.
- **Keep a labelled test set** and measure quality again whenever a parser, model or prompt changes.

## Search and RAG
- Split on document structure such as headings and table boundaries. Keep title, section and page with every chunk.
- Remove boilerplate and near copies before embedding.
- Record the embedding model per vector. Changing the model means embedding everything again.
- Carry updates, deletions and access permissions through to chunks and vectors, and filter on permissions at query time.
- Test retrieval on real questions separately from the quality of the answers.

## Monitor
Items received, processed and failed; delay; extraction quality on a regular sample; cost per item; and changes in the mix of types or languages.
