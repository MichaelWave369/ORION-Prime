# First Witness Integrity native graph probe

The standalone Rust probe checks the bounded dependency graph operation
duplicated in Python. It validates submitted topology, computes each node's
inclusive ancestor mask, and lists shared-source pairs. It rejects cycles
anywhere in the graph; two witness rows using the same source correlate.
Independent trust, metadata completeness, registry pins, freshness, and
transitive grouping of pairwise witness correlations are higher-layer
responsibilities. No probe result authenticates a source or grants authority.

From the repository root:

```sh
rustc --edition=2021 -D warnings -O native/first-witness-integrity/main.rs -o /tmp/orion-witness-probe
python native/first-witness-integrity/check.py --binary /tmp/orion-witness-probe
```

Input is one newline-terminated ASCII record of at most 1,450 bytes, with
single spaces. Fields: `ORION_WITNESS_GRAPH_V1`, node count (at most 64),
witness count (at most 12), that many node rows as canonical unsigned decimal
bitmasks of immediate parents, then that many witness rows as canonical
unsigned decimal node indexes. A graph may be empty. Output: status,
simulation-only bit (1), authority bit (0), reason, all inclusive ancestor
masks, masks for the requested witnesses, and shared pairs as witness-row
indexes joined by `:`. The last three fields use comma-separated lists or
`-` for empty lists. Malformed input exits with status 2. Well-formed
cyclic input exits 0 with a semantic `REFUSED` decision and no partial
closure. No network service, filesystem state, or learned input is used.
