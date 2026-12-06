# Preflight and resume a large file import

The `import-file` command reads canonical CSV or an Apple Health `export.xml`, snapshots it to private temporary disk, validates every record, and spools normalized observations before making any network write. It then uses the existing authenticated stage/commit API in batches of at most 1,000 observations. XML elements are discarded as they are processed; the file is not held in memory.

Create the source in Connections first, and keep one person's records per workspace. With `SOMAFOLD_TOKEN` configured in your environment or private `.env`:

```sh
# Preview counts and unsupported types; no network writes.
uv run somafold import-file export.xml --adapter apple-health-xml --source-id YOUR_SOURCE_ID --timezone Europe/London
# Send validated batches to your service.
uv run somafold import-file export.xml --adapter apple-health-xml --source-id YOUR_SOURCE_ID --timezone Europe/London --url https://your-service.example --commit
```

For CSV use `--adapter canonical-csv`. Canonical CSV must contain its own valid time zones, units and identities. XML timestamps retain their supplied offsets; the named zone supplies the observation's local context. Default batch size is 1,000; use `--batch-size` for a smaller server request budget. Oversized payloads still respect the server's 2 MiB limit.

After a lost connection, repeat the **same file, source, adapter, timezone and batch size**. Deterministic idempotency keys replay committed receipts, including when the commit succeeded but its response was lost. No local progress counter skips server validation. The file is preflighted again on restart. Existing revisions, deleted-record tombstones and source authorization continue to apply; this does not silently overwrite existing changed records.

Whole-file preflight prevents syntax/record-validation failures from causing partial uploads. Server conflicts or network failures can still leave **earlier batches committed**: there is no transaction spanning the entire file. The snapshot plus spool require temporary disk space proportional to the input, inside a private directory deleted on normal exit. Hard process termination may require local temporary-file cleanup. Unknown XML types are counted, never silently promoted to observations; after 256 distinct unknown types, further types share an overflow counter. ZIP is not accepted; extract `export.xml` locally first. The browser's existing single-request limits remain unchanged.

## Real-data matched comparison

Ten independent public Sleep-EDF recordings, **27,597 epochs**. Expert intervals were expanded into consecutive intervals of at most 30 seconds with identical covered durations; this is lossless format conversion, not extra independent measurements. Each recording used its own disposable account/database. UTC was consistently assigned because EDF does not provide a timezone.

A correctly manually chunked existing converter/API and the new importer produced **identical normalized content and sleep duration in all 10 recordings**. Lost first-commit-response injection followed by restart also produced identical content, exactly three committed import batches per recording, and **zero additional observations**. All ten unsplit files exceeded the old converter's 1,000-supported-observation limit.

Total elapsed time across the ten files: manual chunks **1.116 s**, streaming **1.173 s**, interrupted-and-restarted streaming **1.515 s**. The new path was approximately **5.1% slower** than correct manual chunking on this local in-process transport. Its benefit is automatic whole-file preflight/batching/recovery, **not faster imports**. A user-time or usability advantage has not yet been measured.

This product uses deterministic record processing, so this experiment uses expert-labeled real data rather than adding an unrelated ML model. It measures import fidelity and recovery, not sleep prediction, medical accuracy or health outcomes.

[Protocol, runner and all outcomes](../research/streaming-import). Contains information from [Sleep-EDF Expanded 1.0.0](https://physionet.org/content/sleep-edfx/1.0.0/), made available under [ODC-By 1.0](https://opendatacommons.org/licenses/by/1-0/). Credit: Bob Kemp and Sleep-EDF contributors. Source checksums are retained; raw recordings are not committed.

## Reproduce

Populate the verified first ten annotation files using `research/sleep-edf/evaluate.py --recordings 10` as described in [the original public-data evaluation](../research/sleep-edf). Preserve that study's previous results before running it. Then:

```sh
uv run --extra dev --with pyedflib==0.1.42 python research/streaming-import/run.py
```

The runner refuses to overwrite `results.json`; preserve or move previous reports explicitly before another run. No live service database or real private health account is opened.
