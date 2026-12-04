# Deployment and operations

The reference deployment runs on one personal Google Cloud VM. Terraform declares the isolated project, VPC, reserved IPv4, private artifact bucket, scoped identity and BigQuery dataset. Read the saved plan and verify the project, identity, billing destination, allowed resources and spend limit before applying. Store plans, state, secret material and operator-specific receipts outside Git.

## Start a validation window

1. Use an isolated personal Google Cloud CLI configuration and confirm the CLI and ADC identities independently. Set the project, zone and instance explicitly.
2. Start the instance and wait for the guest SSH service. Connect over IAP with a pinned host key. Keep TCP 22 restricted to IAP and publish only TCP 443.
3. Stage checksum-verified images and model assets in the private bucket. On the guest, set the site hostname, the approved Vertex configuration, and root-readable secrets in an ignored environment file. Use the configured Compose release files with `up -d --no-build --wait`. Keep PostgreSQL, pgvector and MCP on the internal network.
4. Verify the public certificate and `/api/health`, confirm the model provider and observe the required workload within the agreed budget. Caddy uses TLS-ALPN-01 and persists its certificate state. The reference VM is stopped between validation windows, so certificate renewal requires an active proxy.

## Stop, recover and tear down

Stop Compose without removing volumes. Run `gcloud compute instances stop INSTANCE --project=PROJECT --zone=ZONE`, then verify `TERMINATED` using `gcloud compute instances describe`. The static export can be hosted independently. The reference endpoint does not serve while the VM is stopped.

Preserve PostgreSQL volumes and checkpoints through a release. After a database-format or extension upgrade use a compatible forward release or a separately authorized recovery. Do not reopen public access on a known vulnerable image. The simulated business rollback reverses an approved strategy and is independent of release recovery.

Teardown requires explicit authorization and a reviewed destroy plan. Determine what to retain from BigQuery, the private bucket, and the VM disk. Remove the serving workload and dependent resources in dependency order. Keep Terraform state until deletion is verified. Preserve unrelated projects and billing resources.


## Product-quality release

The existing guest uses the security Compose override followed by `compose.answer-quality.yaml`. Include both when restarting the reviewed release. The latter selects the tested advisor and web images and leaves the existing PostgreSQL service and its volumes intact. The public demo includes ML Insights and the architecture and video views. Close the VM validation window through the standard stop procedure.
