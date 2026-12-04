# Security maintenance and release gate

The prior managed acceptance identified a checkpoint deserialization blocker. The coordinated local candidate changes LangGraph from 0.5.4 to 1.2.25, `langgraph-checkpoint` from 2.1.2 to 4.3.2, and PostgreSQL saver from 2.0.23 to 3.2.1. The API uses the upstream serializer with an explicit MessagePack allowlist. The legacy JSON constructor fallback was specifically relevant to user-influenced checkpoint data. Database network isolation did not by itself close that path.

| Advisory family | Affected surface, remediation and remaining reachability |
| --- | --- |
| CVE-2025-64439 / GHSA-wwqv-p2pp-99h5, PYSEC-2026-2573 and PYSEC-2026-2574 | Legacy serializer could reconstruct objects. The API persisted request-controlled strings in graph state. The 4.3.2 serializer and explicit allowlist replace the vulnerable path. The graph has no configured cache backend or user-writable checkpoint store. PostgreSQL legacy blobs were read under the new serializer. |
| CVE-2026-115883 and PYSEC-2026-3635 | The old PostgreSQL package included unsafe hierarchical store namespace matching. The application uses the checkpoint saver with separately scoped investigation ownership, so it does not invoke that store namespace API. The adapter was still updated to 3.2.1. |
| MCP CVE-2025-66416, CVE-2026-52869, CVE-2026-59950, CVE-2026-59951, CVE-2026-116684/116685/116686 and CVE-2026-115563 | The private HTTP client and stateful server exercise this SDK. Upgraded 1.12.4 to patched 1.30.0. Native SDK structured responses replace the wrapper. Requests use the fixed internal host and disable environment proxy use and redirects, so transport claims cannot be forwarded by a redirect. Public WebSocket MCP and OAuth client flows are absent. |
| Starlette PYSEC-2026-161, PYSEC-2026-1942, PYSEC-2026-2280/2281 and PYSEC-2026-248/249 | FastAPI-facing HTTP parsing and internal MCP share Starlette. Upgraded 0.47.3 to 1.10.0 with FastAPI 0.165.1. The internal authorization middleware retains its gate through the supported API. Static files use Caddy. No Starlette file upload or public form parsing was added. |
| CVE-2026-103484 | pgvector 0.8.0 predates the 0.8.7 IVFFlat build fix. The runtime uses HNSW and accepts no user SQL. Patched 0.8.7 extension binaries and rehearsed the same PostgreSQL major-version upgrade and `ALTER EXTENSION` on an existing isolated volume. |
| Caddy CVE-2026-27586/27587/27588/27590, CVE-2026-45135 and CVE-2026-52844/52845 | Replaced public Caddy 2.10.2 with 2.11.9 and applied available Alpine updates. The clean serving path remains static files and reverse proxy only. The remaining Go dependencies reported by Trivy are x/net/html CVE-2026-78661 and Go JOSE v3 CVE-2026-116587. The proxy does not parse untrusted HTML or accept user-supplied JWKs. |
| npm build-time advisories | Patched Next.js 16.2.9 to 16.5.0 using the lockfile. The production dependency audit now reported zero vulnerabilities. The application serves the static output, with no Node or Next.js server on the VM. |
| Vendor OS advisories | Debian 12 scans still flag unfixed packages. Relevant boundary checks include no public database or MCP listener, SCRAM instead of Kerberos, no writable document upload, no user SQL or SQLite registry in managed serving, no D-Bus service, and no application shell or build execution from requests. Preserve all scan findings and report this as reachability triage. The counts are not zero. |

Verification includes the 15-test Python suite, 3 frontend browser tests and an isolated existing-volume pgvector rehearsal. Python auditing found zero reported advisories against the locked PyPI package versions and identified the two CPU-index wheels it could not map. Containers were audited separately, including those wheels, Debian/Alpine libraries and Go dependencies. The final image evidence preserves the scanner results without suppressing entries.

[Serializer advisory](https://github.com/advisories/GHSA-wwqv-p2pp-99h5) · [pgvector release](https://www.postgresql.org/about/news/pgvector-087-released-3392/) · [Caddy release](https://github.com/caddyserver/caddy/releases/tag/v2.11.9)

## Exact local evidence

| Check | Result |
| --- | --- |
| Python regression | 15 passed, including real MCP protocol, checkpoint restart, scoped follow-up, approval binding, idempotency and rollback. |
| Legacy writer to patched PostgreSQL saver | Existing checkpoint fields for stay date, prior scenario and proposal hash survived decode on the strict serializer. |
| PostgreSQL and pgvector | Upgraded the isolated test database to pgvector 0.8.7 and read the original vector. No managed table or volume was recreated. |
| Browser regression | 3 passed, including desktop, mobile and public accessibility. |
| Local released containers | Healthy through local TLS. The configured private MCP hostname was accepted and an unrecognized Host was rejected with 421 even with an authenticated service request. |
| Dependency scans | npm production audit reported zero findings. PyPI audit reported zero findings for mapped dependencies and identified PyTorch CPU and torchvision CPU as unmapped. |
| Trivy vulnerability database | Backend 183 to 111 rows, PostgreSQL 105 to 99, and web 180 to 4. The four web rows represent two unique advisory/package pairs. No scanner entries were ignored. |
| Setuptools discrepancy | Trivy records CVE-2025-47273 against a 70.3.0 signature. Runtime package metadata found only setuptools 84.2.1 and pip check passed. The containers do not perform user-controlled package installation. |

The JSON receipt lists residual advisory IDs, severities, versions and fix availability. Debian findings with no fix listed are not evidence that Debian is free from the vulnerability. Findings were triaged against the configured network and application features. The maintainers should reassess this release if untrusted document upload, arbitrary SQL, HTTP/3 ingress, browser MCP access, Kerberos or external JWK processing is introduced. Exact scan receipt (private receipt retained locally)

```powershell
python scripts/serving_requirements.py | Set-Content data/local/security-serving.in -Encoding Ascii
uv pip compile data/local/security-serving.in --python-platform x86_64-manylinux_2_28 --python-version 3.12 --torch-backend cpu --generate-hashes -o infra/containers/serving-requirements.txt
python -m pytest -q
npm --prefix ui run typecheck
npm --prefix ui run test -- workbench
```

The PostgreSQL integration and legacy migration tests need the isolated local test database and explicit test environment. They do not use the managed database.

## Final managed security acceptance

**PASS for the tested deployment scope.** The original checkpoint blocker was remediated and verified on the existing personal project. The upgrade preserved the count and identifiers of all 45 existing checkpoint rows. The strict serializer decoded five existing managed checkpoints. pgvector is 0.8.7. A genuine Vertex conference investigation took 15.703 seconds, selected actual tools and returned citations from the registered model and inventory policy. The pending approval survived an API restart, then bound the exact simulated strategy, applied it and rolled it back. A scoped follow-up inherited its stay date.

The final audit retained every scanner finding. Reviewed residual rows concern features or trust boundaries absent from this deployment, upstream packages without a published fix in the scanned Debian release, or an older setuptools signature that differs from the only installed runtime distribution. This PASS is scoped to the existing serving configuration and is not a zero-CVE claim. Reassess if those features are enabled or a vendor ships a fix.

Two Vertex calls recorded 754 input tokens and 502 response-plus-reasoning tokens. At the approved rates that is about $0.0056. The two maintenance VM activations totaled 7 minutes 50 seconds, about $0.0087 of compute at the approved estimate. Direct maintenance inference and compute were about $0.0144 before storage and incidental charges. Invoices were unavailable. Total staged objects remained under the approved 5 GiB, and cumulative validation remained within the existing $2 estimated allowance. The $40 monthly planning budget was unchanged.

All serving containers stopped and a separate Compute Engine describe returned `TERMINATED` at 8:08 PM Pacific. No Terraform changes, new resources or budget changes were made. Machine-readable evidence (private receipt retained locally) · [Operations](MANAGED_OPERATIONS.md)
