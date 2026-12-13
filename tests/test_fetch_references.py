"""docs/references/fetch_references.py: belge indirme betiğinin önkoşulları.

Betik PDF'yi curl ile indirir, sonra ``pymupdf`` ile metne çevirir. ``pymupdf`` yokken eskiden önce indiriyor, sonra
``inspect_pdf``'te ModuleNotFoundError ile çöküyordu: indirilen veri yazılmadan kayboluyordu ve hata hangi paketin
kurulacağını söylemiyordu (2026-12-08, yeni makinede). curl dış süreçtir; sınır olarak yalnız o sahtelenir.
"""

import importlib.util
import re
import subprocess
import sys
import types
from pathlib import Path

import pytest

REPO = Path(__file__).parent.parent
SCRIPT = REPO / "docs" / "references" / "fetch_references.py"
# README ve GEMINI.md'deki yalın kullanım ile betiğin belge dizesindeki seçenekler: hepsi PDF indirir ya da okur.
DOWNLOADING_ARGS = [[], ["--only", "<indirilebilir>"], ["--force"], ["--recheck"]]


def _extras_declaring(package):
    """pyproject'te ``package``'ı listeleyen isteğe bağlı ekler (tomllib 3.11'de geldi, proje >=3.10: regex)."""
    pyproject = (REPO / "pyproject.toml").read_text(encoding="utf-8")
    section = re.search(r"^\[project\.optional-dependencies\]\n(.*?)^\[", pyproject, re.MULTILINE | re.DOTALL).group(1)
    return {name for name, body in re.findall(r"^([\w-]+) = \[(.*?)^\]", section, re.MULTILINE | re.DOTALL)
            if package in {d.lower() for d in re.findall(r'^\s*"([A-Za-z0-9_.-]+)', body, re.MULTILINE)}}


class _CurlCalled(Exception):
    pass


@pytest.fixture
def fetch(monkeypatch, tmp_path):
    """Betiği modül olarak yükler; yazdığı yolları geçici klasöre, curl'ü çağrıldığında duran sahteye çevirir."""
    spec = importlib.util.spec_from_file_location("fetch_references_under_test", SCRIPT)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    base = tmp_path / "docs" / "references"  # main() katalog yolunu ROOT.parents[1]'e göre yazar
    for name, path in (("ROOT", base), ("FILES", base / "files"), ("TEXT", base / "text"),
                       ("INDEX", base / "files" / "index.json"), ("README", base / "README.md")):
        monkeypatch.setattr(module, name, path)
    monkeypatch.setattr(module, "CURL", "curl")  # makinede curl olup olmamasından bağımsız

    def fake_run(cmd, *args, **kwargs):
        raise _CurlCalled(cmd[0])

    monkeypatch.setattr(subprocess, "run", fake_run)
    module.downloadable = next(d["id"] for d in module.load_manifest()["documents"] if not d.get("manual"))
    return module


def _argv(monkeypatch, fetch, args):
    args = [fetch.downloadable if a == "<indirilebilir>" else a for a in args]
    monkeypatch.setattr(sys, "argv", ["fetch_references.py", *args])


@pytest.mark.parametrize("args", DOWNLOADING_ARGS)
def test_without_pymupdf_it_stops_before_downloading_and_names_the_extra(fetch, monkeypatch, capsys, tmp_path, args):
    _argv(monkeypatch, fetch, args)
    monkeypatch.setitem(sys.modules, "pymupdf", None)  # import pymupdf -> ImportError
    assert fetch.main() == 2
    err = capsys.readouterr().err
    named = re.findall(r'pip install -e "\.\[([\w-]+)\]"', err)
    assert len(named) == 1 and _extras_declaring("pymupdf") == {named[0]}  # mesajdaki ek pymupdf'yi kurar
    assert not (tmp_path / "docs").exists()  # ne PDF ne katalog yazıldı


@pytest.mark.parametrize("args", DOWNLOADING_ARGS)
def test_with_pymupdf_it_goes_on_to_download(fetch, monkeypatch, args):
    """Karşı kol: önkoşul denetimi her durumda durdurmuyor, pymupdf varken indirme (curl) başlıyor."""
    _argv(monkeypatch, fetch, args)
    monkeypatch.setitem(sys.modules, "pymupdf", types.ModuleType("pymupdf"))
    with pytest.raises(_CurlCalled):
        fetch.main()


def test_catalog_needs_no_pymupdf_and_tells_how_to_install_it(fetch, monkeypatch, tmp_path):
    """``--catalog`` PDF'ye dokunmaz, pymupdf'siz de çalışır; ürettiği katalog kurulacak eki söyler."""
    _argv(monkeypatch, fetch, ["--catalog"])
    monkeypatch.setitem(sys.modules, "pymupdf", None)
    fetch.ROOT.mkdir(parents=True)  # depoda klasör hep var
    assert fetch.main() == 0
    readme = (fetch.ROOT / "README.md").read_text(encoding="utf-8")
    (extra,) = _extras_declaring("pymupdf")
    assert readme.count(f'pip install -e ".[{extra}]"') == 1
