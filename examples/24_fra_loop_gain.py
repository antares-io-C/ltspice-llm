"""
Örnek 24: LTspice 26.2'nin otomatik FRA'sı (``.fra``) ile döngü kazancı
=======================================================================
Soru: LTspice'ın otomatik FRA'sı döngü kazancı payını doğru ölçüyor mu, ve anahtarlamalı bir dönüştürücüde sonraki
koşumları ``loadstate`` ne kadar kısaltır?

- T1: Payları kapalı biçimde bilinen üç kutuplu doğrusal döngü üç yoldan ölçülür: elle hesap, ``.ac`` Middlebrook
  enjeksiyonu (``raw_loop_margins``) ve ``.fra`` (logdaki satır ``SimulationResult.fra``, Bode dosyası ``fra_margins``).
  Tek değişken ölçüm yöntemidir; devre aynı.
- T2: ADI'nin LTC3306A örneği (LTspice ile gelir, depoya girmez). İlk koşum ``.fra savestate`` ile oturmuş devreyi
  kaydeder, ikinci koşum ``.fra loadstate`` ile oradan başlar (ADI FAQ-AND-TIPS "SMPS Bode Plots", Step 3). Tek
  değişken başlangıç durumudur; süre LTspice'ın logundaki "Total elapsed time".

    python examples/24_fra_loop_gain.py [--rapor <yol>]

LTspice 26.2'den eski sürümde ``.fra`` yoktur; örnek bunu söyleyip çıkar.
"""

import math
import re
import shutil
import sys
import time
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from ltspice_llm import LTSpiceAdapter, fra_margins, raw_loop_margins  # noqa: E402
from ltspice_llm.parser import ALL_TRACES, LogParser, open_raw, raw_axis_values, raw_wave  # noqa: E402
from ltspice_llm.reference import ltspice_data_dir  # noqa: E402
from ltspice_llm.report import (  # noqa: E402
    Column,
    Effect,
    Finding,
    LineChart,
    SimulationReport,
    Study,
    Table,
    Trace,
    format_value,
)
from study_helpers import report_option, save_report  # noqa: E402

NAME = "24_fra_loop_gain"

# Varsayımlar (girdi): üç eş RC kutbu, tamponlar ideal, ters çeviren kazanç K
R = 1e3
C = 159.155e-9
K = 4.0
FP = 1 / (2 * math.pi * R * C)
LOOP = ("R1 x n1 {r:g}\nC1 n1 0 {c:g}\nE1 b1 0 n1 0 1\nR2 b1 n2 {r:g}\nC2 n2 0 {c:g}\nE2 b2 0 n2 0 1\n"
        "R3 b2 n3 {r:g}\nC3 n3 0 {c:g}\nE3 y 0 0 n3 {k:g}\n").format(r=R, c=C, k=K)
AC_CMD = ".ac dec 200 10 100k"
STATE_FILE = "ex24_ltc3306a.state"
ELAPSED_RE = re.compile(r"^Total elapsed time: ([\d.]+) seconds\.\s*$", re.MULTILINE)


def hand_margins():
    """T = K/(1 + jf/fp)³: f0dB = fp·sqrt(K^(2/3) - 1), PM = 180° - 3·atan(f0/fp), -180° fp·tan60°'de, GM = 20·log(8/K)."""
    f0 = FP * math.sqrt(K ** (2 / 3) - 1)
    return {"crossover_hz": f0, "phase_margin_deg": 180 - 3 * math.degrees(math.atan(f0 / FP)),
            "gain_margin_db": 20 * math.log10(8 / K), "phase_crossover_hz": FP * math.tan(math.radians(60))}


def _run(adapter, text, name, **kw):
    res = adapter.run_netlist(text, circuit_name=name, treat_as_text=True, **kw)
    if not res.success:
        raise SystemExit(f"{name} koşumu başarısız: {res.errors}")
    return res


def run_linear(adapter):
    ac = _run(adapter, f"* three-pole loop, Middlebrook\nVinj x y AC 1\n{LOOP}{AC_CMD}\n.save V(x) V(y)\n.end\n",
              "ex24_loop_ac")
    fra = _run(adapter, f"* three-pole loop, automatic FRA\n@1 y x\n{LOOP}.fra\n.end\n", "ex24_loop_fra")
    return ac, fra


def run_switching(adapter):
    src = ltspice_data_dir() / "examples" / "Educational" / "FRA" / "fra_eg1_LTC3306A.asc"
    asc = adapter.workspace_dir / "ex24_ltc3306a.asc"
    shutil.copyfile(src, asc)  # LTspice'ın örneği; çalışma alanında koşar, depoya girmez
    lines = adapter.schematic_to_netlist(asc).splitlines()
    if sum(ln.strip().lower() == ".fra" for ln in lines) != 1:
        raise SystemExit(f"{src.name}: beklenen tek '.fra' satırı yok; ADI örneği değişmiş olabilir")

    def variant(cmd):
        return "\n".join(cmd if ln.strip().lower() == ".fra" else ln for ln in lines) + "\n"

    (adapter.workspace_dir / STATE_FILE).unlink(missing_ok=True)
    save = _run(adapter, variant(f'.fra savestate="{STATE_FILE}"'), "ex24_ltc3306a_save", timeout=900)
    load = _run(adapter, variant(f'.fra loadstate="{STATE_FILE}"'), "ex24_ltc3306a_load", timeout=900)
    return save, load


def ltspice_seconds(res):
    m = ELAPSED_RE.findall(LogParser.read_text(res.log_path))
    if len(m) != 1:
        raise SystemExit(f"{res.log_path}: 'Total elapsed time' satırı {len(m)} kez var")
    return float(m[0])


def log_has(res, pattern):
    return bool(re.search(pattern, LogParser.read_text(res.log_path), re.MULTILINE))


def bode_ac(res):
    raw = open_raw(res.raw_path, traces=ALL_TRACES)
    return np.real(raw_axis_values(raw)), -raw_wave(raw, "V(y)") / raw_wave(raw, "V(x)")


def bode_fra(path):
    raw = open_raw(path, traces=ALL_TRACES)
    return np.real(raw_axis_values(raw)), -raw_wave(raw, "gain_1")  # LTspice'ın gain_1 izi -T


def bode_charts(curves, title, references=True):
    mag = LineChart(f"{title}: |T|", [Trace(lbl, np.log10(f), 20 * np.log10(np.abs(t)), **st)
                                      for lbl, (f, t), st in curves],
                    x_label="frekans", x_unit="log₁₀ Hz", y_label="|T|", y_unit="dB",
                    references=[(0.0, "0 dB")] if references else [], value_decimals=1)
    phase = LineChart(f"{title}: ∠T", [Trace(lbl, np.log10(f), np.degrees(np.unwrap(np.angle(t))), **st)
                                       for lbl, (f, t), st in curves],
                      x_label="frekans", x_unit="log₁₀ Hz", y_label="∠T", y_unit="°",
                      references=[(-180.0, "−180°")] if references else [], value_decimals=0)
    return [mag, phase]


def build_report(adapter, ac, fra, save, load, elapsed):
    hand = hand_margins()
    ac_m = raw_loop_margins(ac.raw_path, "x", "y")["steps"][0]
    [fra_line] = fra.fra
    fra_bode = fra_margins(fra_line["bode_raw"])
    [save_e], [load_e] = save.fra, load.fra
    save_b, load_b = fra_margins(save_e["bode_raw"]), fra_margins(load_e["bode_raw"])
    t_save, t_load = ltspice_seconds(save), ltspice_seconds(load)
    rows = [("Elle hesap", hand), (".ac Middlebrook (raw_loop_margins)", ac_m),
            (".fra log satırı", fra_line), (".fra Bode dosyası (fra_margins)", fra_bode)]
    pm_err = {lbl: abs(m["phase_margin_deg"] - hand["phase_margin_deg"]) for lbl, m in rows[1:]}

    def deg(v, d=2):
        return format_value(v, "°", decimals=d)

    def sec(v):
        return format_value(v, "s", decimals=2)

    rep = SimulationReport(
        "Otomatik FRA", "LTspice 26.2'nin otomatik FRA'sı ile döngü kazancı",
        "Doğrusal döngüde FRA, .ac Middlebrook ve elle hesap; LTC3306A'da savestate/loadstate",
        meta=[("LTspice", adapter.ltspice_version()), ("Koşum süresi", format_value(elapsed, "s", decimals=1)),
              ("Analiz", f"{AC_CMD}; .fra")])
    rep.add_tile("Faz payı, elle hesap", deg(hand["phase_margin_deg"], 3),
                 f"kazanç geçişi {format_value(hand['crossover_hz'], 'Hz', decimals=1)}")
    rep.add_tile("Faz payı, .fra Bode dosyası", deg(fra_bode["phase_margin_deg"], 3),
                 f"log satırı {deg(fra_line['phase_margin_deg'], 1)}")
    rep.add_tile("LTC3306A, loadstate ile süre", sec(t_load), f"savestate'li ilk koşum {sec(t_save)}")
    good = pm_err[".fra Bode dosyası (fra_margins)"] < 0.01 and pm_err[".fra log satırı"] <= 0.05
    rep.add_decision("good" if good else "warn", "FRA doğrulandı" if good else "FRA elle hesaptan sapıyor",
                     f".fra faz payı Bode dosyasından {deg(fra_bode['phase_margin_deg'], 3)}, elle hesap "
                     f"{deg(hand['phase_margin_deg'], 3)}; LTC3306A'da loadstate süreyi {sec(t_save)} → "
                     f"{sec(t_load)} indirdi.")

    t1 = Study(
        "T1", "Doğrusal döngü: üç ölçüm yolu",
        question="Otomatik FRA, payları kapalı biçimde bilinen bir döngüde elle hesabı ve .ac Middlebrook ölçümünü "
                 "veriyor mu?",
        method="Üç eş RC kutbu, ideal tamponlar ve ters çeviren E3 (T = K/(1 + jf/fp)³). Aynı devre: .ac'de döngü "
               "`Vinj x y AC 1` ile açıldı (T = −V(y)/V(x)); .fra'da `@1 y x` cihazıyla (y düşük, x yüksek "
               "empedanslı taraf). Tek değişken ölçüm yöntemi; düğümler aynı.",
        charts=bode_charts([(".ac Middlebrook", bode_ac(ac), {"emphasis": False}),
                            (".fra Bode", bode_fra(fra_line["bode_raw"]), {"slot": 1})], "Doğrusal döngü"),
        table=Table(
            [Column("fc", "kazanç geçişi", "Hz", 1, 2), Column("pm", "faz payı", "°", 1, 3),
             Column("gm", "kazanç payı", "dB", 1, 3), Column("f180", "faz geçişi", "Hz", 1, 2)],
            [(lbl, {"fc": m["crossover_hz"], "pm": m["phase_margin_deg"], "gm": m["gain_margin_db"],
                    "f180": m["phase_crossover_hz"]}) for lbl, m in rows],
            caption="LTspice'ın log satırı frekansı kHz'de üç ondalık, payı 0,1° ve 0,1 dB çözünürlükle yazar."),
        effects=[Effect("ölçüm yöntemi", "döngü x–y", "faz payı", ac_m["phase_margin_deg"],
                        fra_bode["phase_margin_deg"], unit="°", decimals=3, better=None)],
        notes=[f".fra cihazı {fra_line['frequencies_analyzed']} frekansı analiz etti "
               f"({format_value(fra_line['fstart_hz'], 'Hz', decimals=0)} – "
               f"{format_value(fra_line['fend_hz'], 'GHz', 1e9, 0)})."],
    )
    t2 = Study(
        "T2", "LTC3306A: savestate ve loadstate",
        question="Anahtarlamalı dönüştürücüde sonraki FRA koşumlarını loadstate ne kadar kısaltır, payı değiştirir mi?",
        method="ADI'nin `fra_eg1_LTC3306A.asc` örneği değiştirilmeden netliste çevrildi; yalnız `.fra` satırı değişti: "
               f"ilk koşum `.fra savestate=\"{STATE_FILE}\"`, ikinci `.fra loadstate=\"{STATE_FILE}\"`. Süre "
               "LTspice'ın logundaki \"Total elapsed time\"; paylar log satırından ve Bode dosyasından.",
        charts=bode_charts([("savestate", bode_fra(save_e["bode_raw"]), {"emphasis": False}),
                            ("loadstate", bode_fra(load_e["bode_raw"]), {"slot": 1})], "LTC3306A"),
        table=Table(
            [Column("t", "LTspice süresi", "s", 1, 2), Column("ss", "kararlı hal", "ms", 1e-3, 4),
             Column("fc", "kazanç geçişi", "kHz", 1e3, 3), Column("pm_line", "faz payı (log)", "°", 1, 1),
             Column("pm_bode", "faz payı (Bode)", "°", 1, 3)],
            [(lbl, {"t": t, "ss": e["steady_state_s"], "fc": b["crossover_hz"], "pm_line": e["phase_margin_deg"],
                    "pm_bode": b["phase_margin_deg"]})
             for lbl, t, e, b in (("savestate (ilk koşum)", t_save, save_e, save_b),
                                  ("loadstate (sonraki koşum)", t_load, load_e, load_b))],
            caption="Kazanç geçişi ve Bode faz payı fra_margins ile Bode dosyasından."),
        effects=[
            Effect("loadstate", ".fra satırı", "LTspice süresi", t_save, t_load, unit="s", decimals=2,
                   better="lower"),
            Effect("loadstate", ".fra satırı", "faz payı (Bode)", save_b["phase_margin_deg"],
                   load_b["phase_margin_deg"], unit="°", decimals=3, better=None),
        ],
        notes=[f"{lbl}: {w}" for lbl, res in (("savestate", save), ("loadstate", load)) for w in res.warnings],
    )
    rep.add_study(t1)
    rep.add_study(t2)

    rep.add_finding(Finding(
        "LTspice'ın Bode izi −T",
        cause="`.fra_1.raw`'daki `gain_1` izi döngü kazancının eksi işaretlisi (DC'de −K).",
        handling="`fra_margins` payları T = −gain_1 ile hesaplar; .ac Middlebrook eğrisiyle aynı grafikte örtüşür.",
        result=f"Bode dosyasından faz payı {deg(fra_bode['phase_margin_deg'], 3)}, elle hesaptan farkı "
               f"{deg(pm_err['.fra Bode dosyası (fra_margins)'], 4)}.",
        status="good" if good else "warn", status_label="doğrulandı" if good else "sapma var"))
    d_pm = abs(load_b["phase_margin_deg"] - save_b["phase_margin_deg"])
    rep.add_finding(Finding(
        "loadstate kararlı hali yeniden algılar",
        cause="ADI'ye göre `delay` verilmezse LTspice yüklenen durumdan sonra kararlı hali yeniden arar; analiz biraz "
              "farklı bir anda başlar.",
        handling="İki koşumun payları aynı yöntemle (Bode dosyası) karşılaştırıldı.",
        result=f"Süre {sec(t_save)} → {sec(t_load)}; kararlı hal "
               f"{format_value(save_e['steady_state_s'], 'ms', 1e-3, 4)} → "
               f"{format_value(load_e['steady_state_s'], 'ms', 1e-3, 4)}; faz payı farkı {deg(d_pm, 3)}.",
        status="good" if t_load < t_save else "warn", status_label="kısaldı" if t_load < t_save else "kısalmadı"))

    rep.add_check("Elle hesap ile .ac faz payı farkı", deg(pm_err[".ac Middlebrook (raw_loop_margins)"], 4),
                  "good" if pm_err[".ac Middlebrook (raw_loop_margins)"] < 0.01 else "warn",
                  "Middlebrook enjeksiyonunun yönü ve devre doğru kurulmuş.")
    rep.add_check("Elle hesap ile .fra log satırı farkı", deg(pm_err[".fra log satırı"], 3),
                  "good" if pm_err[".fra log satırı"] <= 0.05 else "warn",
                  "Satır payı 0,1° çözünürlükle yazar; fark yarım basamaktan küçük olmalı.")
    saved = log_has(save, r"^Simulation state saved to file .*" + re.escape(STATE_FILE))
    loaded = log_has(load, r"^State file \".*" + re.escape(STATE_FILE) + r"\" loaded successfully\.\s*$")
    rep.add_check("Durum dosyası yazıldı ve yüklendi", "evet" if saved and loaded else "hayır",
                  "good" if saved and loaded else "warn",
                  "İlk logda \"Simulation state saved to file\", ikincide \"State file ... loaded successfully.\"")
    rep.add_runs("T1", [(".ac Middlebrook", ac), (".fra", fra)])
    rep.add_runs("T2", [("savestate", save), ("loadstate", load)])

    rep.assumptions = [
        ("Doğrusal döngü", f"Üç eş RC kutbu (R = {format_value(R, 'kΩ', 1e3, 0)}, C = "
         f"{format_value(C, 'nF', 1e-9, 3)}, fp = {format_value(FP, 'Hz', decimals=1)}), ideal tamponlar, "
         f"K = {K:g}."),
        ("LTC3306A", "ADI'nin LTspice ile gelen `fra_eg1_LTC3306A.asc` örneği, değerleri değiştirilmeden; yalnız "
         "`.fra` satırına savestate/loadstate eklendi."),
        ("Süre", "LTspice'ın kendi ölçtüğü süre; makineye ve çözücü iş parçacığı sayısına bağlı."),
    ]
    rep.open_items = [
        "loadstate'li koşumda bileşen değeri değiştirmek ADI'ye göre mümkün; payın böyle bir değişiklikte ilk koşumla "
        "tutarlı kaldığını ayrıca deneyin.",
        "Donanımda döngü kazancını enjeksiyon trafosu ve ağ analizörüyle ölçün.",
    ]
    return rep


def main(argv=None):
    args = sys.argv[1:] if argv is None else argv
    adapter = LTSpiceAdapter()
    version = tuple(int(x) for x in re.findall(r"\d+", adapter.ltspice_version() or "")[:2])
    if version < (26, 2):
        print(f"Otomatik .fra LTspice 26.2 ile geldi; kurulu sürüm {adapter.ltspice_version()}. Örnek atlandı.")
        return 0
    t0 = time.perf_counter()
    ac, fra = run_linear(adapter)
    save, load = run_switching(adapter)
    elapsed = time.perf_counter() - t0
    for lbl, res in (("fra", fra), ("savestate", save), ("loadstate", load)):
        e = res.fra[0]
        print(f"{lbl:9s} fc = {e['crossover_hz']:.6g} Hz  PM = {e['phase_margin_deg']} deg  "
              f"LTspice {ltspice_seconds(res):.2f} s")
    save_report(build_report(adapter, ac, fra, save, load, elapsed), report_option(args, f"{NAME}.html"))
    return 0


if __name__ == "__main__":
    sys.exit(main())
