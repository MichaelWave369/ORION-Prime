# First Relapse Association native probe

This isolated Rust leaf duplicates the Python strict interval association
primitive. It assumes the inputs are already expressed on a common bounded
simulation clock. It neither acquires a measurement nor validates request
metadata or authenticates lineage. It does not issue authority.

```sh
rustc --edition=2021 -D warnings -O native/first-relapse-association/main.rs -o /tmp/orion-relapse-association
python native/first-relapse-association/check.py --binary /tmp/orion-relapse-association
```

Input is one ASCII LF-terminated record of at most 96 bytes:
`ORION_RELAPSE_ASSOCIATION_V1 CAPTURE CANDIDATE`, single spaces. Each interval
is canonical inclusive `START:END`, bounded integer seconds 0 to 1,000,000,
or `-` for unknown. Output is a relation, simulation-only bit (1), authority
bit (0), and inclusive intersection or `-`. Full inclusion of the capture
is WITHIN; partial overlap is OVERLAP, not confirmation. Even an overlap
consisting of one shared endpoint is retained. Missing intervals produce
UNKNOWN, not DISJOINT. Malformed records return `REFUSED 1 0 -`, exit 2.
