"""
Tezgâh ölçümü ile simülasyonun karşılaştırılması (`ltspice_llm.bench`).

Beklenen değerler elle hesaptır. Kurallar `specs.py`'nin kurallarıdır, yenisi uydurulmaz:
- Uyum: |tezgâh - simülasyon| <= U_tezgâh + U_model ise PASS (sınır dahil, specs.py "Sınırlar dahildir"); belirsizlikler
  üst sınır olarak verildiği için doğrusal toplanır (specs.py modül belgesi: "ikisi de üst sınır olarak verildiği için
  doğrusal toplanır (ihtiyatlı taraf)"). Hiç belirsizlik verilmemişse karar verilemez: UNVERIFIED ("Doğrulanamayan spec
  geçmiş sayılmaz").
- Spec: tezgâh değeri `check_specs` ile, koruma bandı U_spec + U_tezgâh (JCGM 106:2012 8.3.2/8.3.3, specs.py).
"""
import json
import math

import pytest
from hypothesis import given
from hypothesis import strategies as st

from ltspice_llm.bench import BenchReading, bench_study, bench_table, compare_bench, load_bench_readings


def one(result):
    [row] = result["results"]
    return row


def test_reading_within_the_combined_uncertainty_agrees():
    row = one(compare_bench([BenchReading("vout", 3.30, "V", uncertainty=0.02)], {"vout": 3.31}))
    assert row["status"] == "PASS" and row["bench"] == 3.30 and row["simulated"] == 3.31
    assert row["difference"] == pytest.approx(-0.01) and row["allowed"] == 0.02
    assert row["relative"] == pytest.approx(-0.01 / 3.31)


def test_reading_outside_the_combined_uncertainty_disagrees():
    row = one(compare_bench([BenchReading("vout", 3.25, "V", uncertainty=0.02)], {"vout": 3.31}))
    assert row["status"] == "FAIL" and row["difference"] == pytest.approx(-0.06)


@pytest.mark.parametrize("bench_u, model_u, status", [
    (0.25, None, "PASS"),     # |1.5 - 1.25| = 0.25 = U: sınır dahil
    (0.125, 0.125, "PASS"),   # doğrusal toplam 0.25; kareler toplamının kökü 0.177 olurdu (FAIL)
    (0.125, None, "FAIL"),
])
def test_uncertainties_add_linearly_and_the_bound_is_inclusive(bench_u, model_u, status):
    model = {"vout": model_u} if model_u is not None else None
    row = one(compare_bench([BenchReading("vout", 1.5, uncertainty=bench_u)], {"vout": 1.25}, model_uncertainty=model))
    assert row["status"] == status and row["allowed"] == bench_u + (model_u or 0.0)


def test_without_any_uncertainty_agreement_is_not_decided():
    row = one(compare_bench([BenchReading("vout", 3.30)], {"vout": 3.31}))
    assert row["status"] == "UNVERIFIED" and row["difference"] == pytest.approx(-0.01)
    assert row["reason"].count("belirsizlik") == 1


def test_model_uncertainty_alone_is_enough_and_spice_suffixes_are_read():
    row = one(compare_bench([BenchReading("ripple", 0.018)], {"ripple": 0.0175}, model_uncertainty={"ripple": "1m"}))
    assert row["status"] == "PASS" and row["allowed"] == pytest.approx(1e-3)


def test_measurement_names_match_ltspice_lowercase_and_missing_ones_are_unverified():
    result = compare_bench([BenchReading("Vout", 3.3, uncertainty=0.1), BenchReading("iq", 1e-3, uncertainty=1e-4)],
                           {"vout": 3.31})
    by_name = {row["name"]: row for row in result["results"]}
    assert by_name["Vout"]["status"] == "PASS"
    assert by_name["iq"]["status"] == "UNVERIFIED" and by_name["iq"]["simulated"] is None
    assert by_name["iq"]["reason"].count("simülasyonda") == 1
    assert (result["agreement"], result["agreed"], result["disagreed"], result["unverified"]) == ("UNVERIFIED", 1, 0, 1)


def test_overall_agreement_is_fail_when_any_reading_disagrees():
    result = compare_bench([BenchReading("a", 1.0, uncertainty=0.1), BenchReading("b", 2.0, uncertainty=0.1),
                            BenchReading("c", 3.0)], {"a": 1.0, "b": 2.5, "c": 3.0})
    assert (result["agreement"], result["agreed"], result["disagreed"], result["unverified"]) == ("FAIL", 1, 1, 1)


def test_all_agreeing_readings_pass_and_repeated_readings_are_kept_apart():
    readings = [BenchReading("vout", 3.30, uncertainty=0.02, conditions="25 °C"),
                BenchReading("vout", 3.32, uncertainty=0.02, conditions="85 °C")]
    result = compare_bench(readings, {"vout": 3.31})
    assert result["agreement"] == "PASS" and [row["conditions"] for row in result["results"]] == ["25 °C", "85 °C"]


def test_a_stepped_run_needs_the_step_to_compare_against():
    steps = [{"vout": 3.0}, {"vout": 3.3}]
    with pytest.raises(ValueError, match="2 adım"):
        compare_bench([BenchReading("vout", 3.3, uncertainty=0.01)], steps)
    assert one(compare_bench([BenchReading("vout", 3.3, uncertainty=0.01)], steps, step=2))["simulated"] == 3.3
    with pytest.raises(ValueError, match="adım 3 yok"):
        compare_bench([BenchReading("vout", 3.3)], steps, step=3)


def test_a_result_object_is_read_per_step_not_as_the_step_average():
    """Steplenmiş sonucun ``measurements`` alanı adım ortalamasıdır (specs.py); karşılaştırma seçilen adıma yapılır."""
    class Result:
        measurements = {"vout": 3.15}
        stepped_measurements = {"vout": [{"step": 1, "vout": 3.0}, {"step": 2, "vout": 3.3}]}

    assert one(compare_bench([BenchReading("vout", 3.3, uncertainty=0.01)], Result(), step=2))["status"] == "PASS"


@pytest.mark.parametrize("value, status", [
    (0.025, "PASS"),         # pay 0.005 >= U = 0.001 + 0.001
    (0.0285, "UNVERIFIED"),  # pay 0.0015 < 0.002: cihaz belirsizliği yok sayılsaydı PASS olurdu
    (0.0335, "FAIL"),        # pay -0.0035 < -0.002
])
def test_bench_value_is_judged_against_the_spec_with_the_instrument_uncertainty(value, status):
    spec = {"ripple": {"max": 0.030, "uncertainty": 0.001, "source": "tasarım gereksinimi"}}
    result = compare_bench([BenchReading("ripple", value, uncertainty=0.001)], {"ripple": 0.02}, specs=spec)
    assert one(result)["spec_status"] == status and result["spec_verdict"] == status


def test_spec_verdict_is_none_when_no_reading_has_a_spec():
    result = compare_bench([BenchReading("vout", 3.3, uncertainty=0.01)], {"vout": 3.3}, specs={"iq": {"max": 1}})
    assert result["spec_verdict"] is None and "spec_status" not in one(result)


@pytest.mark.parametrize("kwargs, message", [
    ({"value": math.nan}, "sonlu"),
    ({"value": 1.0, "uncertainty": -0.1}, "negatif"),
    ({"value": 1.0, "name": " "}, "ad"),
])
def test_invalid_readings_are_refused(kwargs, message):
    with pytest.raises(ValueError, match=message):
        BenchReading(**{"name": "vout", **kwargs})


def test_negative_model_uncertainty_is_refused():
    with pytest.raises(ValueError, match="negatif"):
        compare_bench([BenchReading("vout", 1.0)], {"vout": 1.0}, model_uncertainty={"vout": -1e-3})


def test_csv_with_comma_and_bom_is_loaded(tmp_path):
    path = tmp_path / "bench.csv"
    path.write_bytes("\N{BYTE ORDER MARK}name,value,unit,uncertainty,conditions,instrument,date,source\n"
                     "ripple,0.018,V,0.001,\"VIN 12 V, 2 A\",LAB-42,2026-11-24,scope/r.csv\n".encode("utf-8"))
    [reading] = load_bench_readings(path)
    assert reading == BenchReading("ripple", 0.018, "V", 0.001, "VIN 12 V, 2 A", "LAB-42", "2026-11-24", "scope/r.csv")


def test_csv_with_semicolons_reads_decimal_commas(tmp_path):
    """Türkçe Excel CSV'si: ayraç ';', ondalık ','."""
    path = tmp_path / "bench.csv"
    path.write_text("name;value;uncertainty\nvout;3,301;0,005\n", encoding="utf-8")
    assert load_bench_readings(path) == [BenchReading("vout", 3.301, uncertainty=0.005)]


def test_jsonl_is_loaded(tmp_path):
    path = tmp_path / "bench.jsonl"
    rows = [{"name": "vout", "value": 3.3, "uncertainty": 0.01}, {"name": "iq", "value": 0.0012, "unit": "A"}]
    path.write_text("\n".join(json.dumps(r) for r in rows) + "\n\n", encoding="utf-8")
    assert load_bench_readings(path) == [BenchReading("vout", 3.3, uncertainty=0.01), BenchReading("iq", 0.0012, "A")]


@pytest.mark.parametrize("text, message", [
    ("name,value,probe\nvout,3.3,x\n", "bilinmeyen sütun"),
    ("name,unit\nvout,V\n", "'value'"),
    ("name,value\nvout,18m\n", "satır 2"),  # tezgâh verisi düz sayıdır; SPICE'ın 1M = mili tuzağı buraya taşınmaz
    ("name,value\n", "okuma yok"),
])
def test_bad_csv_is_refused_with_the_line(tmp_path, text, message):
    path = tmp_path / "bench.csv"
    path.write_text(text, encoding="utf-8")
    with pytest.raises(ValueError, match=message):
        load_bench_readings(path)


def test_bench_table_carries_both_values_side_by_side():
    result = compare_bench([BenchReading("vout", 3.30, "V", 0.02, conditions="25 °C")], {"vout": 3.31})
    table = bench_table(result)
    [(label, values)] = table.rows
    assert label.count("vout") == 1 and label.count("25 °C") == 1
    assert values["bench"] == 3.30 and values["simulated"] == 3.31 and values["allowed"] == 0.02
    assert values["difference"] == pytest.approx(-0.01)
    assert [c.key for c in table.columns] == ["bench", "simulated", "difference", "allowed"]


_value = st.floats(min_value=-1e3, max_value=1e3, allow_nan=False, allow_infinity=False)
_u = st.floats(min_value=0, max_value=1e3, allow_nan=False, allow_infinity=False)


@given(_value, _value, _u, _u)
def test_agreement_is_symmetric_in_bench_and_simulation(a, b, ua, ub):
    """Uyum iki değer arasındaki bir ilişkidir: hangisinin tezgâh olduğu kararı değiştirmez."""
    first = one(compare_bench([BenchReading("x", a, uncertainty=ua)], {"x": b}, model_uncertainty={"x": ub}))
    second = one(compare_bench([BenchReading("x", b, uncertainty=ub)], {"x": a}, model_uncertainty={"x": ua}))
    assert first["status"] == second["status"]


@given(_value, _value, _u, _u)
def test_more_uncertainty_never_turns_agreement_into_disagreement(a, b, u, extra):
    narrow = one(compare_bench([BenchReading("x", a, uncertainty=u)], {"x": b}))["status"]
    wide = one(compare_bench([BenchReading("x", a, uncertainty=u + extra)], {"x": b}))["status"]
    assert not (narrow == "PASS" and wide == "FAIL")


def test_a_real_stepped_ltspice_log_is_compared_per_step():
    """Kayıt ref26_cmp_step_c (examples/14: RC, R = 1k, 0-5 V darbe 1 ms açık 1 ms kapalı, .tran 3m,
    .step param c list 1u 100n). Elle: c = 100n'de τ = 0,1 ms, tepe 5(1 - e^-10) = 4,99977 V; c = 1u'da τ = 1 ms ve tepe
    t = 3 ms'de 5 - (5 - 5(1 - e^-1)·e^-1)·e^-1 = 3,58835 V. LTspice adımları c = 100n, 1u sırasıyla yazar (logdaki
    .step satırları)."""
    from pathlib import Path

    from ltspice_llm.parser import LogParser

    parsed = LogParser.parse_text((Path(__file__).parent / "data" / "ref26_cmp_step_c.log.txt").read_text("utf-8"))
    tau = 5 - (5 - 5 * (1 - math.exp(-1)) * math.exp(-1)) * math.exp(-1)
    reading = [BenchReading("V_MAX", 3.60, "V", uncertainty=0.02, conditions="C1 = 1 µF")]
    slow = one(compare_bench(reading, parsed, step=2))
    assert slow["simulated"] == pytest.approx(tau, rel=1e-5) and slow["status"] == "PASS"
    fast = one(compare_bench(reading, parsed, step=1))
    assert fast["simulated"] == pytest.approx(5 * (1 - math.exp(-10)), rel=1e-5) and fast["status"] == "FAIL"
    with pytest.raises(ValueError, match="2 adım"):
        compare_bench(reading, parsed)


@pytest.mark.parametrize("readings, sim, status, label", [
    ([BenchReading("vout", 3.30, uncertainty=0.02)], {"vout": 3.31}, "good", "Simülasyonla uyumlu"),
    ([BenchReading("vout", 3.25, uncertainty=0.02)], {"vout": 3.31}, "critical", "Simülasyonla uyuşmuyor"),
    ([BenchReading("vout", 3.30)], {"vout": 3.31}, "warn", "Karar verilemedi"),
])
def test_bench_study_carries_the_verdict(readings, sim, status, label):
    study = bench_study(compare_bench(readings, sim))
    assert (study.decision.status, study.decision.label) == (status, label) and study.table.rows[0][1]["bench"] == readings[0].value


def test_bench_study_explains_each_reading_that_is_not_agreed_and_renders():
    from ltspice_llm.report import SimulationReport

    readings = [BenchReading("vout", 3.25, "V", 0.02, "VIN 12 V", "LAB-42", "2026-11-24", "scope/v.csv"),
                BenchReading("iq", 1e-3, "A", 1e-4), BenchReading("ripple", 0.018)]
    study = bench_study(compare_bench(readings, {"vout": 3.31, "ripple": 0.0175}))
    assert len(study.notes) == 3
    assert study.notes[0].count("vout (VIN 12 V): fark -0.06") == 1 and study.notes[0].count("LAB-42") == 1
    assert study.notes[1].count("simülasyonda") == 1 and study.notes[2].count("belirsizlik") == 1
    report = SimulationReport("bench", "Tezgâh")
    report.add_study(study)
    page = report.to_html()
    assert page.count("Karar verilemedi") == 0 and page.count("Simülasyonla uyuşmuyor") == 1


def test_relative_difference_is_taken_against_the_magnitude_of_the_simulation():
    """Negatif gerilimde (-3,31 V) tezgâh -3,30 V: fark +0,01, göreli +0,01/3,31 (işaret farkın yönünü korur)."""
    row = one(compare_bench([BenchReading("vneg", -3.30, uncertainty=0.02)], {"vneg": -3.31}))
    assert row["difference"] == pytest.approx(0.01) and row["relative"] == pytest.approx(0.01 / 3.31)


def test_step_numbers_start_at_one():
    with pytest.raises(ValueError, match="adım 0 yok"):
        compare_bench([BenchReading("vout", 3.3)], [{"vout": 3.0}, {"vout": 3.3}], step=0)


def test_simulation_model_and_spec_keys_are_matched_case_insensitively():
    """LTspice .meas adlarını küçük harfe çevirir; kullanıcı sözlükleri her yazımla eşleşmeli.
    Elle: fark 3,30 - 3,31 = -0,01; izin 0,005 + 0,01 = 0,015 (model belirsizliği bulunmasaydı 0,005: FAIL).
    Spec 3,2..3,4: pay 0,1 >= U = 0,005 (cihaz) -> PASS."""
    row = one(compare_bench([BenchReading("vout", 3.30, uncertainty=0.005)], {"VOUT": 3.31},
                            model_uncertainty={"Vout": 0.01},
                            specs={"VOUT": {"min": 3.2, "max": 3.4, "source": "gereksinim"}}))
    assert row["simulated"] == 3.31 and row["allowed"] == pytest.approx(0.015) and row["status"] == "PASS"
    assert row["spec_status"] == "PASS"


@pytest.mark.parametrize("spec_u, reading_u, value, status", [
    (None, 0.001, 0.0295, "UNVERIFIED"),  # spec'te U yok: bant yalnız cihaz U = 0,001; pay 0,0005 < 0,001
    ("1m", 0.001, 0.025, "PASS"),         # SPICE yazımı: 1m + 0,001 = 0,002; pay 0,005 >= 0,002
    ("1m", 0.001, 0.0285, "UNVERIFIED"),  # pay 0,0015 < 0,002
    (0.001, None, 0.0285, "PASS"),        # cihaz U yok: bant 0,001; pay 0,0015 >= 0,001
])
def test_spec_guard_band_combines_spec_and_instrument_uncertainty(spec_u, reading_u, value, status):
    spec = {"max": 0.030, "source": "gereksinim"}
    if spec_u is not None:
        spec["uncertainty"] = spec_u
    row = one(compare_bench([BenchReading("ripple", value, uncertainty=reading_u)], {"ripple": 0.02},
                            specs={"ripple": spec}))
    assert row["spec_status"] == status


def test_bench_study_passes_the_display_unit_to_every_column():
    study = bench_study(compare_bench([BenchReading("ripple", 0.018, uncertainty=0.001)], {"ripple": 0.0175}),
                        unit="mV", scale=1e-3, decimals=2)
    assert [(c.unit, c.scale, c.decimals) for c in study.table.columns] == [("mV", 1e-3, 2)] * 4
