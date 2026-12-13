"""Eigenständigkeit: die Demo trägt ihre gemeinsamen Module als eigene Kopien (keine Importe aus anderen Demos oder aus vormessung\\), und die Kopien sind unverändert.

`idw_rng.py` ist die Kopie der Vorlage `tools/templates/rng_splitmix64_exact.py` des Website-Repos (SplitMix64 mit exakten log/cos); `idw_netz.py` der Netzerzeuger, von dem die
eingefrorenen Tabellen abhängen: jede Änderung ändert Netze und Messzahlen, der Hash muss dann bewusst nachgezogen und die Tabellen neu erzeugt werden."""

import ast
import hashlib
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
HASHES = {
    "idw_rng.py": "d69b2b2fd67c1234cc0d79249676a662a2189d02803eea7d2edfb04b7a505a3f",
    "idw_netz.py": "c1d3f6427a8d6e2865e4de44fbfb47631977a185eee041027c37c3f43fe89f64",
}
TEMPLATE = ROOT.parent / "sebastianhanisch-website" / "tools" / "templates" / "rng_splitmix64_exact.py"


def _sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes().replace(b"\r\n", b"\n")).hexdigest()


@pytest.mark.parametrize("name", sorted(HASHES))
def test_kopie_ist_unveraendert(name):
    assert _sha(ROOT / name) == HASHES[name], f"{name} wurde geändert: Tabellen neu erzeugen und den Hash in tests/test_copies.py nachziehen"


def test_rng_gleich_der_vorlage_falls_sie_da_ist():
    if not TEMPLATE.exists():
        pytest.skip("Vorlage nur im Arbeitsordner vorhanden (nicht in der CI)")
    assert _sha(ROOT / "idw_rng.py") == _sha(TEMPLATE)


def test_keine_importe_aus_anderen_demos_oder_der_vormessung():
    local = {p.stem for p in ROOT.glob("*.py")}
    for path in list(ROOT.glob("*.py")) + list((ROOT / "tools").glob("*.py")) + list((ROOT / "tests").glob("*.py")):
        for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
            names = [a.name for a in node.names] if isinstance(node, ast.Import) else ([node.module] if isinstance(node, ast.ImportFrom) and node.module else [])
            for n in names:
                top = n.split(".")[0]
                assert not top.endswith("_demo") and top not in {"vormessung", "ep"}, (path.name, n)
                if top.startswith("idw_"):
                    assert top in local, (path.name, n)


def test_kein_hash_funktion_als_zufalls_seed():
    """Kein hash() als Seed (Python randomisiert Zeichenketten je Prozess): die Module nutzen SplitMix64 mit ganzzahligen Seeds."""
    for path in ROOT.glob("*.py"):
        for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
            if isinstance(node, ast.Call) and getattr(node.func, "id", None) == "hash":
                raise AssertionError(f"hash() in {path.name} Zeile {node.lineno}")
