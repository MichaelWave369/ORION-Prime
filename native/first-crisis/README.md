# First Crisis native watchdog parity

This dependency-free Rust executable duplicates only the synthetic tick
observer in `orion/crisis/watchdog.py`. It does not connect to a service,
spawn a worker, authenticate identity, approve action or operate equipment.
A restart recommendation is a boolean observation, not an effect.

```sh
rustc --edition 2021 -D warnings -O native/first-crisis/main.rs -o /tmp/orion-crisis-watchdog
python native/first-crisis/check.py --binary /tmp/orion-crisis-watchdog
```

The bounded ASCII packet is header `ORION_WATCHDOG_V1` and ten
whitespace-separated tokens: tick, last heartbeat, last progress, snapshot
tick, unavailable specialist bitmask (First Council order, low bit first),
valid-output bit, expiration tick, Guardian-available bit, remaining budget
and used retries. Optional times use `-`; booleans are `0` or `1`. Input
bytes are capped at 256 and unsigned integer fields at 1,000,000.
The four response fields are mode, diagnostic-worker recovery-request bit,
authority (always `none`) and ordered comma-separated findings (or `-`).
Malformed packets emit the fail-closed `hold 0 none invalid_input` and exit
2. The caller must also hold on I/O failure or absent output.

The parity driver exercises 517 inputs, including all 512 combinations of
nine independently varied conditions plus missing clocks, Guardian-mask
redundancy and clock extremes. It separately checks 13 malformed inputs.
Raw transport parity does not assert hardware independence, real-world
timeouts, production reliability, or privilege. Linux x86-64 Rust 1.85.1
was verified. Python remains the simulation reference.
