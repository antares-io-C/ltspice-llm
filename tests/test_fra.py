"""
LTspice 26.2'nin otomatik frekans yanıtı analizi (``.fra``): logdan döngü kazancı payları (`parse_fra_results`),
adaptörün sonucu (`SimulationResult.fra`) ve Bode ``.raw``'ından paylar (`fra_margins`).

Kayıtlar gerçek LTspice 26.2.1 çıktısı (``python examples/14_record_flow_fixtures.py fra``). Log satırlarının biçimi:
ADI CIRCUIT-ELEMENTS-REFERENCE "Frequency Response Analyzer" > "Results".

Beklenen değerler elle hesap. Üç eş kutuplu döngü, fp = 1/(2π·1k·159.155n) = 1000,0 Hz, T = K/(1 + jf/fp)³:
  f0dB = fp·sqrt(K^(2/3) - 1), PM = 180° - 3·atan(f0dB/fp), faz -180° geçişi fp·tan 60°, orada |T| = K/8 → GM = 20·log10(8/K).
İki kutupluda f0dB = fp·sqrt(K - 1), PM = 180° - 2·atan(f0dB/fp). Toleranslar LTspice'ın yazdığı basamaktır:
"FRA Instance" satırı frekansı Hz'de bir ondalıkla (0.1 Hz, 12.3 Hz), kHz ve Megahertz'te üç ondalıkla (1.233 kHz,
1232.820 Megahertz; mHz ve GHz yazmaz), payı 0,1° ve 0,1 dB çözünürlükle yazar; ``nobode``
satırı 6 anlamlı basamak (1232.82 Hz) ve 0,001 çözünürlükle.
"""
import math
import re
from pathlib import Path

import pytest

from ltspice_llm import SimulationResult
from ltspice_llm.parser import LogParser, parse_fra_results
from ltspice_llm.stability import fra_margins

DATA = Path(__file__).parent / "data"
FP = 1 / (2 * math.pi * 1e3 * 159.155e-9)
F180 = FP * math.tan(math.radians(60))


def three_pole(k):
    f0 = FP * math.sqrt(k ** (2 / 3) - 1)
    return f0, 180 - 3 * math.degrees(math.atan(f0 / FP)), 20 * math.log10(8 / k)


def fra(name):
    return parse_fra_results((DATA / f"{name}.log.txt").read_text(encoding="utf-8"))


def test_bode_line_gives_the_hand_calculated_margins():
    f0, pm, gm = three_pole(4)
    [entry] = fra("ref26_fra_loop3_k4")
    assert entry["instance"] == "@1" and entry["source"] == "bode"
    assert entry["crossover_hz"] == pytest.approx(f0, rel=5e-4)  # "1.233 kHz": kHz çarpanı uygulanmalı
    assert entry["phase_margin_deg"] == pytest.approx(pm, abs=0.05)
    assert entry["gain_margin_db"] == pytest.approx(gm, abs=0.05)
    assert entry["phase_crossover_hz"] == pytest.approx(F180, rel=5e-4)
    # Anahtarlamayan devre küçük sinyal AC ile ölçülür: varsayılan 1 Hz - 1 GHz (ADI "Circuits That Do Not Switch")
    assert (entry["frequencies_analyzed"], entry["fstart_hz"], entry["fend_hz"]) == (94, 1.0, 1e9)
    assert entry["not_measured"] == [] and entry["problems"] == []


def test_unstable_loop_has_a_negative_phase_margin_and_no_gain_margin():
    f0, pm, _ = three_pole(16)
    [entry] = fra("ref26_fra_loop3_k16")
    assert entry["crossover_hz"] == pytest.approx(f0, rel=5e-4)
    assert entry["phase_margin_deg"] == pytest.approx(pm, abs=0.05)
    assert entry["phase_margin_deg"] < 0
    # LTspice faz -180°'yi (gain_1'de 0°) f0dB'nin altında geçtiği için kazanç payını ölçmez ve nedenini yazar
    assert entry["gain_margin_db"] is None and entry["phase_crossover_hz"] is None
    assert entry["not_measured"] == ["Gain Margin not measured (phase does not cross 0 degrees)"]
    assert entry["problems"] == []


def test_nobode_reports_the_sweep_line_with_more_digits():
    f0, pm, gm = three_pole(4)
    [entry] = fra("ref26_fra_loop3_nobode")
    assert entry["source"] == "sweep"
    assert entry["crossover_hz"] == pytest.approx(f0, rel=5e-6)
    assert entry["phase_margin_deg"] == pytest.approx(pm, abs=5e-4)
    assert entry["gain_margin_db"] == pytest.approx(gm, abs=5e-4)
    assert entry["phase_crossover_hz"] == pytest.approx(F180, rel=5e-6)
    assert entry["sweep"]["crossover_hz"] == entry["crossover_hz"]


def test_loop_gain_below_unity_has_no_crossover():
    [entry] = fra("ref26_fra_loop3_k05")
    assert entry["source"] == "bode"
    assert (entry["crossover_hz"], entry["phase_margin_deg"], entry["gain_margin_db"]) == (None, None, None)
    assert entry["not_measured"] == ["Phase Margin and Gain Margin not measured (gain does not fall through 0dB)"]


def test_two_pole_loop_never_reaches_minus_180_degrees():
    [entry] = fra("ref26_fra_loop2_k4")
    assert entry["crossover_hz"] == pytest.approx(FP * math.sqrt(3), rel=5e-4)
    assert entry["phase_margin_deg"] == pytest.approx(60.0, abs=0.05)
    assert entry["gain_margin_db"] is None


def test_stepped_run_gives_one_entry_per_step_from_the_measurement_tables():
    """Steplenmiş koşumda LTspice "FRA Instance" satırı yazmaz; payları adım başına PhaseMargin_1/GainMargin_1
    tablosuna yazar ("inf": ölçülmedi)."""
    log = LogParser.parse_text((DATA / "ref26_fra_loop3_step.log.txt").read_text(encoding="utf-8"))
    assert [(e["instance"], e["step"], e["params"]) for e in log.fra] == [("@1", 1, {"k": 4.0}), ("@1", 2, {"k": 16.0})]
    k4, k16 = log.fra
    f0, pm, gm = three_pole(4)
    assert k4["source"] == "step_table"
    assert k4["crossover_hz"] == pytest.approx(f0, rel=5e-6)
    assert k4["phase_margin_deg"] == pytest.approx(pm, abs=5e-4)
    assert k4["gain_margin_db"] == pytest.approx(gm, abs=5e-4)
    assert k4["phase_crossover_hz"] == pytest.approx(F180, rel=5e-6)
    f0, pm, _ = three_pole(16)
    assert k16["crossover_hz"] == pytest.approx(f0, rel=5e-6)
    assert k16["phase_margin_deg"] == pytest.approx(pm, abs=5e-4)
    assert k16["gain_margin_db"] is None and k16["phase_crossover_hz"] is None
    assert k16["not_measured"] == ["GainMargin: inf (LTspice measured no gain margin)"]


def test_delay_after_tstop_is_a_problem_not_a_result():
    [entry] = fra("ref26_fra_delay_after_tstop")
    assert "crossover_hz" not in entry and "phase_margin_deg" not in entry  # sonuç satırı yok
    assert len(entry["problems"]) == 2
    assert entry["problems"][0].startswith("Warning: no frequencies of FRA instance @1 were analysed")
    assert entry["problems"][1] == ("FRA Instance @1: no time points and no frequencies were recorded; "
                                    "nothing was analysed.")


def test_circuit_that_does_not_settle_is_an_error_of_the_instance():
    text = (DATA / "ref26_fra_not_settled.log.txt").read_text(encoding="utf-8")
    [entry] = parse_fra_results(text)
    assert "crossover_hz" not in entry
    assert len(entry["problems"]) == 1
    assert entry["problems"][0].startswith("Error: FRA @1: the circuit had not settled by 0.006 seconds.")
    assert LogParser.parse_text(text).errors == entry["problems"]


def test_impedance_run_has_no_margin_line():
    [entry] = fra("ref26_fra_zm_rc")
    assert entry["instance"] == "@z1"
    assert "crossover_hz" not in entry and "phase_margin_deg" not in entry
    assert entry["frequencies_analyzed"] == 91
    assert entry["notes"] == ["FRA @z1: ignored its amplitude, which this circuit's analysis does not use."]


def test_switching_converter_reports_steady_state_switching_frequency_and_raw_tone():
    """ADI'nin LTC3306A FRA örneği (LTspice ile gelir): anahtarlamalı devre zaman tanımında ölçülür."""
    [entry] = fra("ref26_fra_ltc3306a")
    assert entry["crossover_hz"] == pytest.approx(180528.0)
    assert entry["phase_margin_deg"] == pytest.approx(81.1)
    assert entry["gain_margin_db"] is None
    assert entry["steady_state_s"] == pytest.approx(0.00102179)
    assert entry["switching_frequency_hz"] == pytest.approx(1998007.69074386)
    assert entry["raw_tone"] == {"freq_hz": 193981.0, "from_s": 0.00102179, "to_s": 0.00115253}


def test_adi_reference_example_lines_keep_the_bode_line_and_the_sweep_slope():
    """LTspice 26.2.1 bizim koşumlarımızda eğimli f0dB satırını yazmadı; biçim ADI'nin belgesinden, birebir:
    CIRCUIT-ELEMENTS-REFERENCE "Frequency Response Analyzer" > "Results"."""
    text = ("FRA @1: f0dB = 94452.6 Hz, phase margin = 63.628 deg, slope -20.61 dB/decade\n"
            "FRA Instance @1: F(0dB) = 94.249 kHz, Phase Margin = 63.8 degrees, Gain Margin = 13.2 dB at 261.651 kHz\n")
    [entry] = parse_fra_results(text)
    assert entry["source"] == "bode"
    assert (entry["crossover_hz"], entry["phase_margin_deg"]) == (pytest.approx(94249.0), pytest.approx(63.8))
    assert (entry["gain_margin_db"], entry["phase_crossover_hz"]) == (pytest.approx(13.2), pytest.approx(261651.0))
    assert entry["sweep"] == {"crossover_hz": pytest.approx(94452.6), "phase_margin_deg": pytest.approx(63.628),
                              "slope_db_per_decade": pytest.approx(-20.61)}


def test_log_without_fra_has_no_entries():
    assert parse_fra_results((DATA / "ref26_ac_loop3.log.txt").read_text(encoding="utf-8")) == []


def test_fra_entries_reach_the_llm_dict():
    entry = {"instance": "@1", "crossover_hz": 1233.0}
    res = SimulationResult(success=True, netlist_path=Path("x.net"), fra=[entry])
    assert res.to_llm_dict()["fra"] == [entry]
    assert "fra" not in SimulationResult(success=True, netlist_path=Path("x.net")).to_llm_dict()


def test_bode_raw_margins_match_the_hand_calculation():
    """LTspice'ın gain_1 izi -T'dir (DC'de -4): payı ∠gain_1'in 0°'ye uzaklığından ölçer. fra_margins işareti çevirip
    stability_margins'e verir; 10 nokta/dekadlık ızgarada aradeğerleme hatası 1e-4'ün altında."""
    f0, pm, gm = three_pole(4)
    m = fra_margins(DATA / "ref26_fra_loop3_k4.fra_1.raw")
    assert m["trace"] == "gain_1"
    assert m["crossover_hz"] == pytest.approx(f0, rel=1e-4)
    assert m["phase_margin_deg"] == pytest.approx(pm, abs=0.01)
    assert m["gain_margin_db"] == pytest.approx(gm, abs=0.01)
    assert m["phase_crossover_hz"] == pytest.approx(F180, rel=1e-4)


def test_bode_raw_margins_agree_with_ltspice_for_a_switching_converter():
    """Anahtarlamalı LTC3306A: LTspice'ın kendi satırı F(0dB) = 180.528 kHz, PM = 81.1° (aynı .raw'dan, 0,1° çözünürlük)."""
    m = fra_margins(DATA / "ref26_fra_ltc3306a.fra_1.raw")
    assert m["crossover_hz"] == pytest.approx(180528.0, rel=3e-6)  # satır 1 Hz çözünürlüklü (3 ondalık kHz)
    assert m["phase_margin_deg"] == pytest.approx(81.1, abs=0.05)  # satırın yuvarlaması
    assert m["gain_margin_db"] is None


def test_fra_margins_refuses_a_stepped_bode_raw():
    """Steplenmiş koşumun Bode dosyası (Flags "stepped"): adımlar ana .log'da, paylar sonucun fra alanında."""
    # open_raw da reddeder ama yanındaki .fra_1.log'u ister; LTspice o dosyayı yazmaz, yönlendirme yanlış olurdu
    with pytest.raises(ValueError, match=r"steplenmiş bir \.fra koşumu; adım başına paylar sonucun 'fra' alanında"):
        fra_margins(DATA / "ref26_fra_loop3_step.fra_1.raw")


def test_fra_margins_refuses_an_empty_bode_raw():
    """Gecikme Tstop'tan sonra: LTspice 0 noktalı bir .fra_1.raw yazar (kayıt, No. Points: 0)."""
    with pytest.raises(ValueError, match="frekans noktası"):
        fra_margins(DATA / "ref26_fra_delay_after_tstop.fra_1.raw")


def test_fra_margins_refuses_an_impedance_raw():
    with pytest.raises(ValueError, match="impedance_z1"):
        fra_margins(DATA / "ref26_fra_zm_rc.fra_z1.raw")


# --- Gerçek LTspice ile: adaptörün sonucu (LTspice yoksa ya da .fra'sız eski sürümse atlanır)
@pytest.fixture(scope="module")
def adapter(tmp_path_factory):
    from ltspice_llm import LTSpiceAdapter

    try:
        ad = LTSpiceAdapter(workspace_dir=tmp_path_factory.mktemp("fra_ws"), solver_threads=1)
    except FileNotFoundError:
        pytest.skip("LTspice bu makinede kurulu değil")
    version = tuple(int(x) for x in re.findall(r"\d+", ad.ltspice_version() or "")[:2])
    if version < (26, 2):
        pytest.skip(f"otomatik .fra LTspice 26.2 ile geldi; kurulu sürüm {ad.ltspice_version()}")
    return ad


def test_adapter_returns_fra_margins_and_the_bode_raw(adapter):
    f0, pm, gm = three_pole(4)
    net = (DATA / "ref26_fra_loop3_k4.net").read_text(encoding="utf-8")
    res = adapter.run_netlist(net, circuit_name="fra_k4", treat_as_text=True)
    assert res.success, res.errors
    [entry] = res.fra
    assert entry["crossover_hz"] == pytest.approx(f0, rel=5e-4)
    assert entry["phase_margin_deg"] == pytest.approx(pm, abs=0.05)
    assert Path(entry["bode_raw"]).name == "fra_k4.fra_1.raw"
    assert fra_margins(entry["bode_raw"])["gain_margin_db"] == pytest.approx(gm, abs=0.01)
    assert res.to_llm_dict()["fra"][0]["phase_margin_deg"] == entry["phase_margin_deg"]


def test_adapter_warns_when_an_fra_device_analysed_nothing(adapter):
    net = (DATA / "ref26_fra_delay_after_tstop.net").read_text(encoding="utf-8")
    res = adapter.run_netlist(net, circuit_name="fra_late", treat_as_text=True)
    assert res.success  # LTspice bunu hata saymaz: sonuç yok
    nothing = "FRA Instance @1: no time points and no frequencies were recorded; nothing was analysed."
    assert res.warnings.count(nothing) == 1
    assert sum(w.startswith("Warning: no frequencies of FRA instance @1") for w in res.warnings) == 1
    assert res.fra[0]["bode_raw"] is not None  # dosya var ama boş: fra_margins reddeder
    with pytest.raises(ValueError, match="frekans noktası"):
        fra_margins(res.fra[0]["bode_raw"])


# --- analyze_loop_stability aracı .fra koşumunda (LTspice çalıştırmaz; kayıtlı Bode dosyaları çalışma alanında)
@pytest.fixture
def fra_workspace_adapter(tmp_path):
    import shutil
    import sys

    from ltspice_llm import LTSpiceAdapter

    adapter = LTSpiceAdapter(executable_path=sys.executable, workspace_dir=tmp_path / "ws")
    adapter.workspace_dir.mkdir(parents=True, exist_ok=True)
    shutil.copy(DATA / "ref26_fra_loop3_k4.fra_1.raw", adapter.workspace_dir / "buck.fra_1.raw")
    return adapter


def test_loop_tool_reads_fra_bode_files_without_nodes(fra_workspace_adapter):
    from ltspice_llm import handle_tool_call

    f0, pm, gm = three_pole(4)
    res = handle_tool_call("analyze_loop_stability", {"circuit_name": "buck"}, adapter=fra_workspace_adapter)
    assert res["status"] == "SUCCESS" and res["source"] == "fra"
    [inst] = res["instances"]
    assert (inst["instance"], inst["bode_raw"], inst["trace"]) == ("@1", "buck.fra_1.raw", "gain_1")
    assert inst["crossover_hz"] == pytest.approx(f0, rel=1e-4)
    assert inst["phase_margin_deg"] == pytest.approx(pm, abs=0.01)
    assert inst["gain_margin_db"] == pytest.approx(gm, abs=0.01)


def test_loop_tool_reports_an_impedance_device_as_an_error_entry(fra_workspace_adapter):
    import shutil

    from ltspice_llm import handle_tool_call

    shutil.copy(DATA / "ref26_fra_zm_rc.fra_z1.raw", fra_workspace_adapter.workspace_dir / "buck.fra_z1.raw")
    res = handle_tool_call("analyze_loop_stability", {"circuit_name": "buck"}, adapter=fra_workspace_adapter)
    assert res["status"] == "SUCCESS"
    gain, zout = res["instances"]
    assert gain["instance"] == "@1" and "error" not in gain
    assert zout["instance"] == "@z1" and zout["error"].count("impedance_z1") == 1
    (fra_workspace_adapter.workspace_dir / "buck.fra_1.raw").unlink()
    only_z = handle_tool_call("analyze_loop_stability", {"circuit_name": "buck"}, adapter=fra_workspace_adapter)
    assert only_z["status"] == "ERROR" and only_z["message"].count("impedance_z1") == 1


def test_loop_tool_uses_the_ac_run_when_nodes_are_given(fra_workspace_adapter):
    """Düğüm verilince araç .ac (Middlebrook) koşumunu okur; aynı adla eski bir .fra Bode dosyası dursa da."""
    import shutil

    from ltspice_llm import handle_tool_call

    ws = fra_workspace_adapter.workspace_dir
    shutil.copy(DATA / "ref26_ac_loop3.raw", ws / "buck.raw")
    shutil.copy(DATA / "ref26_ac_loop3.log.txt", ws / "buck.log")
    res = handle_tool_call("analyze_loop_stability", {"circuit_name": "buck", "loop_input": "x", "loop_output": "y"},
                           adapter=fra_workspace_adapter)
    assert res["status"] == "SUCCESS" and res["loop_gain"] == "-V(y)/V(x)" and "source" not in res


@pytest.mark.parametrize("nodes", [{"loop_input": "x"}, {"loop_output": "y"}])
def test_loop_tool_with_one_node_does_not_fall_back_to_fra(fra_workspace_adapter, nodes):
    """Tek düğüm verilince de .ac yolu: eksik düğüm hata verir, eski .fra Bode dosyasının payları dönmez."""
    import shutil

    from ltspice_llm import handle_tool_call

    ws = fra_workspace_adapter.workspace_dir
    shutil.copy(DATA / "ref26_ac_loop3.raw", ws / "buck.raw")
    shutil.copy(DATA / "ref26_ac_loop3.log.txt", ws / "buck.log")
    res = handle_tool_call("analyze_loop_stability", {"circuit_name": "buck", **nodes}, adapter=fra_workspace_adapter)
    assert res["status"] == "ERROR" and "source" not in res


def test_loop_tool_still_needs_nodes_when_there_is_no_fra_file(fra_workspace_adapter):
    from ltspice_llm import handle_tool_call

    res = handle_tool_call("analyze_loop_stability", {"circuit_name": "other"}, adapter=fra_workspace_adapter)
    assert res["status"] == "ERROR" and res["message"].count(".raw dosyası bulunamadı") == 1


def test_fra_without_an_fra_device_is_an_error():
    """LTspice 26.2.1 cihazsız .fra'da analiz yapmaz, çıkış kodu 0 döner ve logda Error: öneki yoktur: ".FRA requires at
    least one enabled fra device." Eskiden koşum başarılı görünüyordu (ölçüm 2026-12-09)."""
    log = LogParser.parse_text((DATA / "ref26_fra_no_device.log.txt").read_text(encoding="utf-8"))
    assert log.errors == [".FRA requires at least one enabled fra device."]


# --- Adaptörün FRA yolu, gerçek LTspice 26.2.1 kaydını yeniden oynatan sahte süreçle (LTspice gerektirmez). Sahte olan
# yalnızca gerçek sınır (subprocess.Popen): başlatılınca kayıtlı çıktıları netlistin yanına yazar ve rc=0 döner.
class _ReplayPopen:
    outputs = {}

    def __init__(self, cmd, **kwargs):
        netlist = Path(cmd[-1])
        for suffix, source in type(self).outputs.items():
            netlist.with_suffix(suffix).write_bytes((DATA / source).read_bytes())
        self.pid, self.returncode = 999, 0

    def communicate(self, timeout=None):
        return "", ""


@pytest.fixture
def replayed(tmp_path, monkeypatch):
    import sys

    import ltspice_llm.adapter as adapter_mod
    from ltspice_llm import LTSpiceAdapter

    monkeypatch.setattr(adapter_mod.subprocess, "Popen", _ReplayPopen)
    adapter = LTSpiceAdapter(executable_path=sys.executable, workspace_dir=tmp_path / "ws", solver_threads=1)

    def run(case, outputs):
        _ReplayPopen.outputs = outputs
        net = (DATA / f"{case}.net").read_text(encoding="utf-8")
        return adapter.run_netlist(net, circuit_name="loop", treat_as_text=True)

    return run


def test_replayed_fra_run_carries_margins_and_the_bode_file(replayed):
    f0, pm, gm = three_pole(4)
    res = replayed("ref26_fra_loop3_k4", {".log": "ref26_fra_loop3_k4.log.txt", ".raw": "ref26_fra_loop3_k4.raw",
                                          ".fra_1.raw": "ref26_fra_loop3_k4.fra_1.raw"})
    assert res.success and res.errors == [] and res.warnings == []
    [entry] = res.fra
    assert entry["crossover_hz"] == pytest.approx(f0, rel=5e-4)
    assert entry["phase_margin_deg"] == pytest.approx(pm, abs=0.05)
    assert Path(entry["bode_raw"]) == res.netlist_path.with_name("loop.fra_1.raw")
    assert fra_margins(entry["bode_raw"])["gain_margin_db"] == pytest.approx(gm, abs=0.01)
    assert res.to_llm_dict()["fra"] == res.fra


def test_replayed_fra_device_that_analysed_nothing_becomes_a_warning(replayed):
    res = replayed("ref26_fra_delay_after_tstop", {".log": "ref26_fra_delay_after_tstop.log.txt",
                                                   ".raw": "ref26_fra_delay_after_tstop.raw"})
    assert res.success  # LTspice hata yazmaz, rc=0: sonucun olmadığını yalnız uyarı söyler
    nothing = "FRA Instance @1: no time points and no frequencies were recorded; nothing was analysed."
    assert res.warnings.count(nothing) == 1
    assert sum(w.startswith("Warning: no frequencies of FRA instance @1") for w in res.warnings) == 1
    assert res.fra[0]["bode_raw"] is None


def test_replayed_fra_without_a_device_fails(replayed):
    res = replayed("ref26_fra_no_device", {".log": "ref26_fra_no_device.log.txt"})
    assert not res.success
    assert res.errors == [".FRA requires at least one enabled fra device."]


def test_rerun_with_the_same_name_detaches_the_old_bode_file(replayed):
    """Aynı circuit_name'li yeni koşum .fra_1.raw'ın da üzerine yazar: eski sonuç onu başka koşumun verisi olarak
    göstermemeli (raw_path/log_path gibi)."""
    outputs = {".log": "ref26_fra_loop3_k4.log.txt", ".raw": "ref26_fra_loop3_k4.raw",
               ".fra_1.raw": "ref26_fra_loop3_k4.fra_1.raw"}
    first = replayed("ref26_fra_loop3_k4", outputs)
    second = replayed("ref26_fra_loop3_k4", outputs)
    assert first.superseded and first.fra[0]["bode_raw"] is None
    assert second.fra[0]["bode_raw"] is not None


@pytest.mark.parametrize("case, problem", [
    # Satırda "FRA" sözcüğü yok: "Error: Instance @1: ..."
    ("ref26_fra_single_freq", 'Error: Instance @1: only one frequency is to be analyzed ("fstart" = "fend")'),
    # Derleyici biçimi "<netlist>(4): FRA Instance @1 ...": sorun satırın mesaj kısmıdır
    ("ref26_fra_grounded_terminal", "FRA Instance @1 has a grounded terminal, with no refnode specified"),
])
def test_device_errors_in_other_formats_belong_to_the_device(case, problem):
    [entry] = fra(case)
    assert entry["instance"] == "@1" and "crossover_hz" not in entry
    assert len(entry["problems"]) == 1 and entry["problems"][0].startswith(problem)


def test_loop_gain_that_could_not_be_measured_is_a_problem():
    """LTspice 26.2.1 bu satırı denemelerimizde yazmadı; biçim ADI CIRCUIT-ELEMENTS-REFERENCE "Results"ten birebir."""
    [entry] = parse_fra_results("FRA @1: the loop gain could not be measured: …\n")
    assert entry["problems"] == ["FRA @1: the loop gain could not be measured: …"] and entry["notes"] == []


@pytest.mark.parametrize("case, scale, half_digit", [
    ("ref26_fra_loop3_k4_0p1hz", 1e-4, 0.05),  # C = 1.59155m, fstart=10m: "F(0dB) = 0.1 Hz ... at 0.2 Hz"
    ("ref26_fra_loop3_k4_10hz", 0.01, 0.05),   # C = 15.9155u: "12.3 Hz ... at 17.3 Hz"
    ("ref26_fra_loop3_k4_100hz", 0.1, 0.05),   # C = 1.59155u: "123.3 Hz ... at 173.2 Hz"
    ("ref26_fra_loop3_k4", 1.0, 0.5),          # "1.233 kHz ... at 1.732 kHz"
    ("ref26_fra_loop3_k4_1meg", 1e3, 500),     # C = 159.155p: "1.233 Megahertz ... at 1.732 Megahertz" (MHz değil)
    ("ref26_fra_loop3_k4_1g", 1e6, 500),       # C = 159.155f, fend=10G: "1232.820 Megahertz" (GHz değil)
])
def test_frequency_units_of_the_bode_line_are_scaled(case, scale, half_digit):
    """Kutup C ile ölçeklenir (fp = 1/(2π·1k·C)); paylar değişmez, frekanslar fp ile orantılı. Tolerans satırın yarım
    son basamağı ya da LTspice'ın kendi kesinliği 2e-6 (``nobode`` satırı 1232.82 Hz, el hesabı 1232.818 Hz)."""
    f0, pm, gm = three_pole(4)
    [entry] = fra(case)
    assert entry["problems"] == []
    assert entry["crossover_hz"] == pytest.approx(f0 * scale, rel=2e-6, abs=half_digit)
    assert entry["phase_crossover_hz"] == pytest.approx(F180 * scale, rel=2e-6, abs=half_digit)
    assert entry["phase_margin_deg"] == pytest.approx(pm, abs=0.05)
    assert entry["gain_margin_db"] == pytest.approx(gm, abs=0.05)


def test_unknown_frequency_unit_is_a_problem_not_a_silent_none():
    """Ölçülmemiş birim (örnek: "GHz") tahmin edilmez; pay sessizce None olmak yerine sorun olarak bildirilir."""
    line = "FRA Instance @1: F(0dB) = 1.233 GHz, Phase Margin = 27.1 degrees, Gain Margin = 6.0 dB at 1.732 GHz"
    [entry] = parse_fra_results(line + "\n")
    assert entry["crossover_hz"] is None and entry["phase_margin_deg"] == 27.1
    assert len(entry["problems"]) == 1 and entry["problems"][0].endswith(line)


def test_analysis_start_time_is_read():
    """Kayıttaki satır: "FRA @1: 94 frequencies analyzed, 1 Hz to 1e+09 Hz, starting at t = 4.88281e-11 seconds.\""""
    [entry] = fra("ref26_fra_loop3_k4")
    assert entry["analysis_start_s"] == 4.88281e-11


def test_replayed_empty_bode_file_is_attached_but_refused(replayed):
    """Gerçek LTspice analiz yapmayan cihaz için de 0 noktalı .fra_1.raw yazar (kayıt): dosya sonuca bağlanır,
    fra_margins onu nedeniyle reddeder."""
    res = replayed("ref26_fra_delay_after_tstop", {".log": "ref26_fra_delay_after_tstop.log.txt",
                                                   ".raw": "ref26_fra_delay_after_tstop.raw",
                                                   ".fra_1.raw": "ref26_fra_delay_after_tstop.fra_1.raw"})
    assert res.success and res.fra[0]["bode_raw"] is not None
    with pytest.raises(ValueError, match="frekans noktası"):
        fra_margins(res.fra[0]["bode_raw"])


def test_replayed_fra_error_is_an_error_not_also_a_warning(replayed):
    """'Error:' önekli FRA hatası LTspice'ın hatasıdır; adaptör onu uyarılara kopyalamaz."""
    res = replayed("ref26_fra_not_settled", {".log": "ref26_fra_not_settled.log.txt"})
    assert not res.success
    assert sum(e.startswith("Error: FRA @1: the circuit had not settled by 0.006 seconds") for e in res.errors) == 1
    assert res.warnings == []


def test_replayed_compiler_fra_error_is_an_error_not_also_a_warning(replayed):
    """Derleyici biçimli FRA hatası öneksizdir ama LogParser onu zaten hata sayar; uyarıya ikinci kez girmez."""
    res = replayed("ref26_fra_grounded_terminal", {".log": "ref26_fra_grounded_terminal.log.txt"})
    assert not res.success
    assert sum("FRA Instance @1 has a grounded terminal" in e for e in res.errors) == 1
    assert res.warnings == []


def test_fra_margins_refuses_a_raw_that_is_not_fra_bode_data():
    """Sıradan .ac kaydı (ref26_ac_rc.raw, Plotname "AC Analysis") Bode verisi değildir."""
    with pytest.raises(ValueError, match=r"\.fra Bode verisi değil"):
        fra_margins(DATA / "ref26_ac_rc.raw")


def test_fra_margins_takes_an_explicit_trace_and_refuses_a_missing_one():
    path = DATA / "ref26_fra_loop3_k4.fra_1.raw"
    assert fra_margins(path, trace="gain_1") == fra_margins(path)
    with pytest.raises(ValueError, match=r"'gain_9' izi yok; mevcut izler: gain_1"):
        fra_margins(path, trace="gain_9")
    # Varsayılan seçimin reddettiği empedans kaydında açık iz kullanılır (yeniden seçilmez)
    assert fra_margins(DATA / "ref26_fra_zm_rc.fra_z1.raw", trace="impedance_z1")["trace"] == "impedance_z1"
