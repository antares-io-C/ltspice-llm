"""
Sayı kuyruğu tuzakları (`number_tail_warnings`, `run_netlist` uyarısı).

Kaynak: ADI SPICE-SYNTAX-REFERENCE "Engineering Multipliers": sayıdan sonraki tanınmayan harfler yok sayılır;
"`1M` means 1 milliohm (1e-3), NOT 1 megaohm"; "`C23 N1 N2 4Farads`" 4 femtofarad'dır (F femto, "arads" yok sayılır);
"`4.7Âµ` equals `4.7`" (bozuk kodlanmış µ çarpan değildir). LTspice bunlarda hata vermez; `.options reject_number_tails`
verir ama `100pF` ve `5V`'yi de reddeder (examples/12). İlk iki tuzağı examples/12 LTspice'ta ölçer (1 V / 1M = 1000 A,
|I(C)| = 2π·f·4 fF).
"""
import sys
from pathlib import Path

import pytest
from hypothesis import given
from hypothesis import strategies as st

import ltspice_llm.adapter as adapter_mod
from ltspice_llm import LTSpiceAdapter
from ltspice_llm.netlist import number_tail_warnings

DATA = Path(__file__).parent / "data"


def warned(line):
    return number_tail_warnings(f"* title\n{line}\n.op\n.end\n")


@pytest.mark.parametrize("line, read, fix", [
    ("R1 a 0 1M", "(1m Ω)", "1Meg yazın"),             # ADI: 1M = 1 miliohm
    ("R1 a 0 2.2MOhm", "(2.2m Ω)", "2.2Meg yazın"),    # Ohm da yok sayılır, M yine mili
    ("R1 a 0 4M7", "(4.7m Ω)", "4.7Meg yazın"),        # ADI "Important Rules": 6K34 = 6.34K, bütün çarpanlarda
    # LTspice 26.2.1 ölçümü (examples/12 "Gömülü ondalık"): rakamlar işaretli sayıya eklenir; nokta ile başlayan ya da
    # biten sayıda yok sayılır
    ("R1 a 0 1.5M7", "(2.2m Ω)", "2.2Meg yazın"),
    ("R1 a 0 -1M5", "(-0.5m Ω)", "-0.5Meg yazın"),
    ("R1 a 0 .1M5", "(0.1m Ω)", "0.1Meg yazın"),
    ("R1 a 0 1.M5", "(1m Ω)", "1Meg yazın"),
    ("R1 a 0 .1M", "(0.1m Ω)", "0.1Meg yazın"),
    ("R1 a 0 -1M", "(-1m Ω)", "-1Meg yazın"),
    ("r1 a 0 1M", "(1m Ω)", "1Meg yazın"),             # SPICE büyük/küçük harf ayırmaz
    ("C23 N1 N2 4Farads", "(4 fF)", "birimsiz yazın"),  # ADI'nin örneği
    ("C1 a 0 1F", "(1 fF)", "birimsiz yazın"),
    ("c1 a 0 1F", "(1 fF)", "birimsiz yazın"),
    ("C1 a 0 4F7", "(4.7 fF)", "birimsiz yazın"),
    ("C1 a 0 4.7Âµ", "değeri 4.7 okur", "'u' yazın"),  # ADI TROUBLESHOOTING "Mis-Encoded Micro Sign": 4.7
    ("R1 a 0 10Âµ", "değeri 10 okur", "'u' yazın"),
    ("C1 a 0 .1Âµ", "değeri .1 okur", "'u' yazın"),
    ("C1 a 0 4.7Î¼", "değeri 4.7 okur", "'u' yazın"),  # ADI: Yunanca μ (U+03BC) aynı yolla Î¼ olur
    ("L1 a 0 2.2Âµ", "değeri 2.2 okur", "'u' yazın"),  # ADI: kondansatör, bobin ya da direnç
])
def test_meaning_changing_tail_is_warned(line, read, fix):
    [warning] = warned(line)
    name, value = line.split()[0], line.split()[3]
    assert warning.startswith(f"{name} {value}: ") and warning.count(read) == 1 and warning.count(fix) == 1


@pytest.mark.parametrize("line", [
    "R1 a 0 1Meg", "R1 a 0 1meg", "R1 a 0 1MEG", "R1 a 0 10mil", "R1 a 0 10Mil", "R1 a 0 1m",   # mega, mil ve bilerek mili
    "R1 a 0 6K34", "R1 a 0 10k", "R1 a 0 4.7kOhm", "R1 a 0 {r}", "R1 a 0 R=1M",
    "C1 a 0 100p", "C1 a 0 100pF", "C1 a 0 10uF", "C1 a 0 1f", "C1 a 0 1µ",    # f küçük: bilerek femto
    "L1 a 0 1M", "L1 a 0 2.2µ", "V1 a 0 5V", "I1 a 0 1M",                                      # M tuzağı direnç için (ADI)
    "* R1 a 0 1M", ".param r=1M", "+ R1 a 0 1M",
])
def test_harmless_or_intended_values_are_not_warned(line):
    assert warned(line) == []


def test_title_line_and_lines_after_end_are_not_read():
    """LTspice ilk satırı başlık sayar, ilk .end'den sonrasını okumaz (ADI .END)."""
    assert number_tail_warnings("R1 a 0 1M\nR2 a 0 1k\n.op\n.end\nR3 a 0 1M\n") == []


def test_every_offending_element_is_listed_once():
    text = "* t\nR1 a 0 1M\nR2 a b 1M\nC1 b 0 4Farads\n.op\n.end\n"
    warnings = number_tail_warnings(text)
    assert len(warnings) == 3 and [sum(w.count(f"{n} ") for w in warnings) for n in ("R1", "R2", "C1")] == [1, 1, 1]


@given(st.floats(min_value=1e-15, max_value=1e15, allow_nan=False, allow_infinity=False),
       st.sampled_from(["", "f", "p", "n", "u", "m", "k", "g", "t", "meg", "Meg", "MEG", "K", "mil"]))
def test_plain_numbers_and_multipliers_are_never_warned(value, multiplier):
    """Kuyruk yalnız çarpansa (ADI "Engineering Multipliers" tablosu) LTspice'ın okuduğu değer yazılanla aynı."""
    assert warned(f"R1 a 0 {value!r}{multiplier}") == []
    assert warned(f"C1 a 0 {value!r}{multiplier}") == []


class _Replay:
    """Kayıtlı LTspice RC koşumunu (examples/14 ``flow``) netlistin yanına yazar."""

    def __init__(self, cmd, **kwargs):
        netlist = Path(cmd[-1])
        for suffix, name in ((".log", "ref26_flow_rc.log.txt"), (".raw", "ref26_flow_rc.raw")):
            netlist.with_suffix(suffix).write_bytes((DATA / name).read_bytes())
        self.pid, self.returncode = 999, 0

    def communicate(self, timeout=None):
        return "", ""


def test_run_netlist_warns_about_a_meaning_changing_tail(tmp_path, monkeypatch):
    """LTspice koşumu başarılı sayar (hata vermez); uyarı netlistten gelir ve LLM'e giden sonuçta görünür."""
    monkeypatch.setattr(adapter_mod.subprocess, "Popen", _Replay)
    ad = LTSpiceAdapter(executable_path=sys.executable, workspace_dir=tmp_path / "ws", solver_threads=1)
    rc = (DATA / "ref26_flow_rc.net").read_text(encoding="utf-8")
    clean = ad.run_netlist(rc, circuit_name="clean", treat_as_text=True)
    assert clean.success and not [w for w in clean.warnings if "1Meg" in w]
    lines = rc.splitlines()
    r_line = next(i for i, ln in enumerate(lines) if ln.upper().startswith("R1 "))
    lines[r_line] = " ".join(lines[r_line].split()[:3] + ["1M"])
    typo = ad.run_netlist("\n".join(lines) + "\n", circuit_name="typo", treat_as_text=True)
    assert typo.success
    [warning] = [w for w in typo.warnings if "1Meg" in w]
    assert warning in typo.to_llm_dict()["warnings"]


@pytest.mark.parametrize("sign, seen", [("\N{MICRO SIGN}", "Âµ"), ("\N{GREEK SMALL LETTER MU}", "Î¼")],
                         ids=["micro-sign", "greek-mu"])
def test_run_netlist_warns_about_a_schematic_saved_as_utf8(tmp_path, monkeypatch, sign, seen):
    """ADI TROUBLESHOOTING "Mis-Encoded Micro Sign": LTspice .asc'yi hep cp1252 okur; UTF-8 kaydedilmiş µ (C2 B5) 'Âµ'
    olur, değer 4.7 okunur, LTspice hata vermez; Yunanca μ (CE BC) aynı yolla 'Î¼' olur. Aynı şema write_asc_file
    ile yazılınca uyarı yok (µ cp1252, μ cp1252'de olmadığı için UTF-16LE)."""
    from ltspice_llm.schematic import write_asc_file

    monkeypatch.setattr(adapter_mod.subprocess, "Popen", _Replay)
    ad = LTSpiceAdapter(executable_path=sys.executable, workspace_dir=tmp_path / "ws", solver_threads=1)
    asc = (f"Version 4\nSHEET 1 880 680\nSYMBOL cap 96 96 R0\nSYMATTR InstName C1\nSYMATTR Value 4.7{sign}\n"
           "FLAG 112 96 0\nTEXT 0 300 Left 2 !.op\n")
    utf8, cp1252 = tmp_path / "utf8.asc", tmp_path / "cp1252.asc"
    utf8.write_bytes(asc.encode("utf-8"))
    write_asc_file(cp1252, asc)
    bad = ad.run_netlist(utf8, circuit_name="utf8")
    [warning] = [w for w in bad.warnings if "Mis-Encoded" in w]
    assert warning.count(f"SYMATTR Value 4.7{seen}") == 1 and warning in bad.to_llm_dict()["warnings"]
    assert not [w for w in ad.run_netlist(cp1252, circuit_name="cp1252").warnings if "Mis-Encoded" in w]
