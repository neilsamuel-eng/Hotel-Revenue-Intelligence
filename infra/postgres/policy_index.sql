CREATE EXTENSION IF NOT EXISTS vector;
CREATE TABLE IF NOT EXISTS policy_passages (
 tenant_id text NOT NULL, corpus text NOT NULL, document_id text NOT NULL,
 hotel_id text NOT NULL, effective date NOT NULL, policy_id text NOT NULL,
 section text NOT NULL, aliases text[] NOT NULL, source text NOT NULL, passage text NOT NULL, parent_context text NOT NULL,
 embedding vector(384) NOT NULL,
 search tsvector GENERATED ALWAYS AS (to_tsvector('english', section || ' ' || passage)) STORED,
 PRIMARY KEY (tenant_id, corpus, document_id)
);
ALTER TABLE policy_passages ENABLE ROW LEVEL SECURITY;
ALTER TABLE policy_passages FORCE ROW LEVEL SECURITY;
CREATE POLICY tenant_policy ON policy_passages USING (tenant_id = current_setting('studio.tenant_id', true));
CREATE INDEX policy_scope ON policy_passages(tenant_id, corpus, hotel_id, effective);
CREATE INDEX policy_text ON policy_passages USING gin(search);
CREATE INDEX policy_vector ON policy_passages USING hnsw(embedding vector_cosine_ops);

