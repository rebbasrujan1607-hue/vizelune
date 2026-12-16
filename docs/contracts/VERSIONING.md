# Contract versioning

The initial interchange version is 1.0.0. It is independent of the master architecture version V3.3. Independently serialized contracts include contract_version; nested value objects inherit the containing contract's interpretation.

The initial reader accepts only 1.0.0. Unknown fields and versions are rejected. A patch may clarify behavior without changing accepted meaning. A minor version may add explicitly compatible optional fields or typed variants; newer readers must explicitly support older versions and their defaults. Older readers may reject newer fields or capabilities. A major version changes structure or meaning and requires a documented migration decision. No reader silently reinterprets an unknown version.

Identifiers use a type prefix followed by a lowercase ASCII key of up to 64 characters. Use a UUID-derived key for generated IDs; readable keys are suitable for fixtures. IDs must be unique within their relevant bundle scope. Job IDs remain UUIDs and engine IDs remain E01–E24 from the V3.3 registry.

Extensions are namespaced metadata with a schema version and bounded scalar values or scalar lists. They cannot override core fields or carry executable payloads. New operational capabilities require explicitly typed contracts and an approved versioning decision. There is no automatic migration framework.
