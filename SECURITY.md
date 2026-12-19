# Security and privacy

This tool processes only deliberately invented, explicitly marked fixtures. Do not provide real judicial case numbers, personal names, parties, confidential documents or credentials. Even public metadata can contain identifying information. A project-specific prefix or hash is not anonymization of real personal data.

- The application has no network client, outbound access, credential configuration or live service queries.
- Synthetic identity prefix, source-field allowlist and public-level fixture marker reject obvious nonconforming inputs; they are not a complete detection mechanism for personal data intentionally placed in fixture fields.
- Aggregate exports contain no case number, record ID, source labels or raw movement details. Tribunal labels must match a bounded uppercase alphanumeric pattern, and exported class/year/month/count fields are numeric or a fixed unknown label; this avoids formula-style prefixes in generated CSV cells. Dashboard cells are escaped.
- Input reads are bounded to 2 MiB, up to 5,000 hits and 500 movement items per accepted record. Duplicate JSON keys and non-finite numbers are rejected.
- Output files are not overwritten without explicit --force, and existing output file symlinks are rejected. Only run in a trusted local directory; concurrent malicious file changes are not addressed.
- The source file hash detects differences between inputs, not proof of completeness, original authorship or authenticity.
- No legal/compliance certification, security audit, court deadline inference or production operational decision is supported.

Before any future real-data adaptation, independently review official terms, permissions and confidentiality obligations, privacy risk, data minimization, retention, access control and applicable law. Such adaptation is intentionally outside this demo.
