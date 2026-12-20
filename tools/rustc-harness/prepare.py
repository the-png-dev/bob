#!/usr/bin/env python3
"""Prépare une copie compilable par rustc des sources Rattle de Bob.

Bob (github.com/Bndrwe/bob) est écrit en Rattle et ne se compile officiellement
qu'avec le compilateur Rattle, lui-même limité à x86-64 Linux. Ce script copie
`../bob/src/*.rt` dans `./src/` et applique les quelques adaptations nécessaires
pour que rustc (dialecte Rust de Rattle) les accepte :

  - suppression de l'attribut Rattle `#[unconfined]` ;
  - suppression de `Drop` dans les `#[derive(...)]` (Rust droppe automatiquement) ;
  - `std::num::MaybeNan` / `std::num::casts::FloatCast` -> shim local ;
  - `core::panicking::abort_at` -> shim local ;
  - contrainte `Unconditional` retirée des objets trait `dyn Fn` ;
  - `thread::ScopeJoinHandle::join()` de Rattle (renvoie T) -> `.join().unwrap()`.

Ce n'est PAS la build prouvée de Rattle : c'est une build rustc non vérifiée,
destinée aux tests fonctionnels sur macOS arm64.
"""

import re
import shutil
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
SRC = HERE.parents[1] / "src"
OUT = HERE / "src"


def sub(text: str, old: str, new: str, count: int = 1) -> str:
    if old not in text:
        raise SystemExit(f"motif introuvable dans les sources : {old!r}")
    return text.replace(old, new) if count == 0 else text.replace(old, new, count)


def transform(name: str, text: str) -> str:
    # Attribut Rattle de permission (IO autorisée pour cli.rt).
    text = re.sub(r"^[ \t]*#\[unconfined\]\n", "", text, flags=re.M)

    # Rattle dérive Drop explicitement ; Rust le fait automatiquement.
    text = re.sub(r"^[ \t]*#\[derive\(Drop\)\]\n", "", text, flags=re.M)
    text = re.sub(r"#\[derive\(Drop,\s*", "#[derive(", text)
    text = re.sub(r"#\[derive\(([^)]*?),\s*Drop\)\]", r"#[derive(\1)]", text)

    if name == "real.rt":
        text = sub(text, "use std::num::MaybeNan;", "use crate::rattle_shim::MaybeNan;")
        text = sub(text, "std::num::casts::FloatCast::cast(", "crate::rattle_shim::FloatCast::cast(", 0)

    if name == "cli.rt":
        text = sub(text, "core::panicking::abort_at(", "crate::rattle_shim::abort_at(", 0)

    if name == "render.rt":
        if "crate::rattle_shim::Unconditional" not in text:
            text = "use crate::rattle_shim::Unconditional;\n" + text
        text = sub(text, "Fn() -> Real + Unconditional + Drop", "Fn() -> Real + Unconditional")
        text = sub(text, " + Sync + Unconditional)", " + Sync)")
        text = sub(
            text,
            "hs.into_iter().map(|hd| hd.join()).collect()",
            "hs.into_iter().map(|hd| hd.join().unwrap()).collect()",
        )

    return text


def main() -> None:
    src = Path(sys.argv[1]) if len(sys.argv) > 1 else SRC
    if not (src / "main.rt").is_file():
        raise SystemExit(f"sources Bob introuvables : {src}")

    if OUT.exists():
        shutil.rmtree(OUT)
    OUT.mkdir(parents=True)
    for path in sorted(src.glob("*.rt")):
        if path.name == "main.rt":
            continue  # remplacé par main.rs (macros + liste des modules)
        OUT.joinpath(path.name).write_text(transform(path.name, path.read_text(encoding="utf-8")))
    print(f"prepared: {len(list(OUT.glob('*.rt')))} modules from {src}")


if __name__ == "__main__":
    main()
