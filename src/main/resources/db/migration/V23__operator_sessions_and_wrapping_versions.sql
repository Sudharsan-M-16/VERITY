CREATE TABLE spring_session (
    primary_id char(36) PRIMARY KEY,
    session_id char(36) NOT NULL UNIQUE,
    creation_time bigint NOT NULL,
    last_access_time bigint NOT NULL,
    max_inactive_interval integer NOT NULL,
    expiry_time bigint NOT NULL,
    principal_name varchar(100)
);
CREATE INDEX spring_session_expiry ON spring_session(expiry_time);
CREATE INDEX spring_session_principal ON spring_session(principal_name);
CREATE TABLE spring_session_attributes (
    session_primary_id char(36) NOT NULL REFERENCES spring_session ON DELETE CASCADE,
    attribute_name varchar(200) NOT NULL,
    attribute_bytes bytea NOT NULL,
    PRIMARY KEY (session_primary_id,attribute_name)
);
GRANT SELECT,INSERT,UPDATE,DELETE ON spring_session,spring_session_attributes TO verity_runtime;

ALTER TABLE provisioned_source_keys ADD COLUMN wrapping_key_id text NOT NULL DEFAULT 'legacy'
    CHECK (wrapping_key_id ~ '^[A-Za-z0-9][A-Za-z0-9_-]{0,63}$');
GRANT UPDATE (wrapping_key_id,wrapped_secret) ON provisioned_source_keys TO verity_runtime;
CREATE TABLE source_key_rewraps (
    key_id text NOT NULL REFERENCES provisioned_source_keys,
    previous_key_id text NOT NULL,
    wrapping_key_id text NOT NULL,
    operator_id text NOT NULL,
    changed_at timestamptz NOT NULL DEFAULT clock_timestamp(),
    PRIMARY KEY (key_id,previous_key_id,wrapping_key_id)
);
GRANT SELECT,INSERT ON source_key_rewraps TO verity_runtime;
