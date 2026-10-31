# RFC: Offline source CI and restoration gates

Status: Proposed with executable CI in the source-migration PR.

Run tracked-file safety, legacy SHA-256 identity checks, Python compilation and a named synthetic unit suite. Use Python 3.12 with requirements-ci.txt. Install dependencies before tests; tests must not retrieve financial data or use credentials. No training, archive-building or ingestion CLI is invoked. CI has read-only contents permissions and no deployment job.

The full legacy suite is not a valid data-free CI target: configuration, schemas, historical reports, datasets and checkpoints were omitted from the attachment. Those tests remain preserved, with BLOCKED/SKIPPED reasons. The first failed NASDAQ collection and the test-process import alias are recorded rather than erased. Pure syntax is not algorithm correctness; synthetic checkpoint round trips are not restoration of the historical trained checkpoint.

Next milestone: recover missing non-sensitive configuration from hash-verified Masters; restore licensed inputs only into an authorized offline workspace; rerun purging, target reconstruction, calibration, checksum, reload and full market-data reproducibility checks. Then preregister SUN v0.2 development-only ablations and prospective evaluation. No model promotion or trading authorization is implied.
