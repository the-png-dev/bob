# rustc harness (unverified local build)

This folder builds Bob with `rustc`/Cargo, without bootstrapping the Rattle compiler.
It started as a copy of the upstream `tools/rustc` harness that was removed in commit
`9369b0a`, extended for the fork changes on top of upstream `main` (`src/gltf.rt`, heightmap
relief, displacement, texture frame, textured GLB export, extra maps).

> **Not verified.** This build does not run Rattle's proofs and does not give Rattle's
> guarantees. Use it for local testing, rendering and development on macOS or Linux.
> For a proved build, use Rattle on x86-64 Linux (`bazel build //:bob_proved`).

## Build

Requirements: Rust (`rustup` or `brew install rust`), Python 3.

```sh
cd tools/rustc-harness
./build.sh                 # builds ./bob (target/release/bob)
./build.sh ~/.local/bin/bob
./bob version
./bob spec
```

Tested on macOS 27 / Apple M1 with rustc 1.100.1 (release build ~650 KB). The build
takes ~10 s.

## How it works

- `prepare.py` copies `../../src/*.rt` into `./src/` and applies the mechanical
  adaptations so rustc accepts the Rattle sources:
  - strips `#[unconfined]` and `Drop` from `#[derive(...)]`;
  - maps Rattle's `std::num::MaybeNan` / `FloatCast`, `core::panicking::abort_at`
    and `Unconditional` to `rattle_shim.rs`;
  - maps `thread::ScopeJoinHandle::join()` to `.join().unwrap()`.
- `main.rs` is the crate root (the `cat!`/`put!` macros and the module list);
  `src/main.rt` of Bob is not compiled.
- `rattle_shim.rs` also provides `String::span`, used by the current upstream `lang.rt`.
- `kernel/` is the Rust copy of Bob's kernel (`is_closed`, `glb`) from commit
  `9369b0a^`, without contracts.

If upstream changes introduce new Rattle-only constructs, `prepare.py` stops with
`motif introuvable` or `cargo` names the missing item; add the corresponding shim or
substitution here.
