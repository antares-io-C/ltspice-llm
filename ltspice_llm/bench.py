"""
Bench Comparison
~~~~~~~~~~~~~~~~
Tezgâhta (donanımda) ölçülen değerleri aynı devrenin simülasyonuyla ve spec'lerle karşılaştırır. LTspice gerektirmez.

Simülasyon ölçüm değildir: rapor "donanımda ölçülecekler"i listeler, bu modül o ölçümler gelince ikisini yan yana koyar
ve kararı açık bir kuralla verir. Kurallar `specs` modülününkilerdir:

- Uyum: |tezgâh - simülasyon| <= U_tezgâh + U_model ise ``PASS`` (sınır dahil), değilse ``FAIL``. Belirsizlikler üst
  sınır olarak verildiği için doğrusal toplanır (ihtiyatlı taraf). Hiçbiri verilmemişse karar verilmez
  (``UNVERIFIED``): sıfır belirsizlikle her fark uyumsuzluk olurdu. Simülasyonda karşılığı olmayan okuma da
  ``UNVERIFIED``'dır.
- Spec: tezgâh değeri `check_specs` ile sınanır; koruma bandı spec'in ``uncertainty``'si artı cihaz belirsizliğidir
  (JCGM 106:2012 8.3.2 korumalı kabul, 8.3.3 korumalı ret).

Tezgâh değerleri düz sayıdır (cihazın ya da Excel'in dışa aktardığı biçim); SPICE çarpanı okunmaz, çünkü ``1M``
SPICE'ta mili, ölçüm notunda çoğunlukla mega demektir. Model belirsizliği ise simülasyon tarafındadır, SPICE yazımıyla
da verilebilir (``"1m"``).
"""

from __future__ import annotations

import csv
import io
import json
import math
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any, Dict, List, Mapping, Optional, Sequence, Tuple, Union

from .quantizer import parse_spice_value
from .specs import check_specs, measurement_steps

__all__ = ["BenchReading", "load_bench_readings", "compare_bench", "bench_table", "bench_study"]

_COLUMNS = ("name", "value", "unit", "uncertainty", "conditions", "instrument", "date", "source")


@dataclass(frozen=True)
class BenchReading:
    """
    Tezgâhta ölçülen bir değer.

    :param name: Karşılık gelen ``.meas`` adı (büyük/küçük harf duyarsız).
    :param value: Okunan değer, ölçümün biriminde.
    :param unit: Birim (yalnız gösterim için; ``.meas`` birim taşımaz).
    :param uncertainty: Cihaz/ölçüm belirsizliği, >= 0, aynı birimde (datasheet'teki doğruluk ya da okuma çözünürlüğü).
    :param conditions: Ölçüm koşulları (giriş gerilimi, yük, sıcaklık).
    :param instrument: Cihaz kimliği.
    :param date: Ölçüm tarihi.
    :param source: Kayıt dosyası ya da not (osiloskop CSV'si, fotoğraf).
    """

    name: str
    value: float
    unit: str = ""
    uncertainty: Optional[float] = None
    conditions: str = ""
    instrument: str = ""
    date: str = ""
    source: str = ""

    def __post_init__(self) -> None:
        if not isinstance(self.name, str) or not self.name.strip():
            raise ValueError(f"tezgâh okumasının adı ('.meas' adı) boş olamaz: {self.name!r}")
        if isinstance(self.value, bool) or not isinstance(self.value, (int, float)) or not math.isfinite(self.value):
            raise ValueError(f"'{self.name}' okumasının değeri sonlu bir sayı olmalı: {self.value!r}")
        u = self.uncertainty
        if u is not None:
            if isinstance(u, bool) or not isinstance(u, (int, float)) or not math.isfinite(u):
                raise ValueError(f"'{self.name}' okumasının belirsizliği sonlu bir sayı olmalı: {u!r}")
            if u < 0:
                raise ValueError(f"'{self.name}' okumasının belirsizliği negatif olamaz: {u!r}")


def _plain_number(text: str, decimal_comma: bool, where: str) -> float:
    cleaned = text.strip().replace(",", ".") if decimal_comma else text.strip()
    try:
        value = float(cleaned)
    except ValueError:
        raise ValueError(f"{where}: '{text}' düz bir sayı değil (tezgâh verisinde SPICE çarpanı okunmaz; "
                         "18m yerine 0.018 yazın)") from None
    return value


def _reading(row: Mapping[str, Any], where: str, decimal_comma: bool = False) -> BenchReading:
    unknown = sorted(set(row) - set(_COLUMNS))
    if unknown:
        raise ValueError(f"{where}: bilinmeyen sütun {unknown} (yalnız {list(_COLUMNS)})")
    if "value" not in row or row["value"] in (None, ""):
        raise ValueError(f"{where}: 'value' sütunu gerekli")
    fields: Dict[str, Any] = {k: v for k, v in row.items() if v not in (None, "")}
    for key in ("value", "uncertainty"):
        if isinstance(fields.get(key), str):
            fields[key] = _plain_number(fields[key], decimal_comma, where)
    try:
        return BenchReading(**fields)
    except (TypeError, ValueError) as exc:
        raise ValueError(f"{where}: {exc}") from None


def load_bench_readings(path: Union[str, Path]) -> List[BenchReading]:
    """
    Tezgâh okumalarını bir ``.csv`` ya da ``.jsonl`` dosyasından okur.

    CSV'nin başlık satırı sütun adlarıdır: ``name`` ve ``value`` gerekli; ``unit``, ``uncertainty``, ``conditions``,
    ``instrument``, ``date``, ``source`` isteğe bağlı. Ayraç ``,`` ya da ``;`` olabilir; ``;``'lü dosyada (Türkçe Excel)
    ondalık ayraç virgüldür. JSONL'de her satır aynı anahtarlarla bir nesnedir. Bilinmeyen sütun hata verir.
    """
    p = Path(path)
    text = p.read_text(encoding="utf-8-sig")
    readings: List[BenchReading] = []
    if p.suffix.lower() == ".jsonl":
        for number, line in enumerate(text.splitlines(), 1):
            if line.strip():
                row = json.loads(line)
                if not isinstance(row, dict):
                    raise ValueError(f"{p.name} satır {number}: nesne bekleniyordu")
                readings.append(_reading(row, f"{p.name} satır {number}"))
    else:
        header = text.splitlines()[0] if text.strip() else ""
        semicolon = ";" in header and "," not in header
        reader = csv.DictReader(io.StringIO(text), delimiter=";" if semicolon else ",")
        for number, row in enumerate(reader, 2):
            readings.append(_reading({k.strip(): v for k, v in row.items() if k is not None},
                                     f"{p.name} satır {number}", decimal_comma=semicolon))
    if not readings:
        raise ValueError(f"{p.name} içinde okuma yok")
    return readings


def _steps(simulated: Any, step: Optional[int]) -> Dict[str, Any]:
    if hasattr(simulated, "stepped_measurements"):
        steps = measurement_steps(simulated)
    elif isinstance(simulated, Mapping):
        steps = [dict(simulated)]
    else:
        steps = [dict(s) for s in simulated]
    if step is None:
        if len(steps) != 1:
            raise ValueError(f"simülasyon {len(steps)} adım içeriyor: tezgâh koşullarına karşılık gelen adımı 'step' "
                             "ile verin (1'den)")
        step = 1
    if not 1 <= step <= len(steps):
        raise ValueError(f"simülasyonda adım {step} yok ({len(steps)} adım)")
    return {str(k).casefold(): v for k, v in steps[step - 1].items()}


def _model_uncertainty(values: Optional[Mapping[str, Any]]) -> Dict[str, float]:
    result: Dict[str, float] = {}
    for name, value in (values or {}).items():
        number = parse_spice_value(value.strip()) if isinstance(value, str) else value
        if isinstance(number, bool) or not isinstance(number, (int, float)) or not math.isfinite(number):
            raise ValueError(f"'{name}' model belirsizliği sonlu bir sayı olmalı: {value!r}")
        if number < 0:
            raise ValueError(f"'{name}' model belirsizliği negatif olamaz: {value!r}")
        result[str(name).casefold()] = float(number)
    return result


def _overall(statuses: Sequence[str]) -> str:
    return "FAIL" if "FAIL" in statuses else "UNVERIFIED" if "UNVERIFIED" in statuses else "PASS"


def compare_bench(
    readings: Sequence[BenchReading],
    simulated: Any,
    specs: Optional[Mapping[str, Any]] = None,
    model_uncertainty: Optional[Mapping[str, Any]] = None,
    step: Optional[int] = None,
) -> Dict[str, Any]:
    """
    Tezgâh okumalarını simülasyonla (ve varsa spec'lerle) karşılaştırır.

    Args:
        readings: `BenchReading` listesi; aynı ad birden çok kez geçebilir (farklı koşul ya da tarih), her biri ayrı
            karşılaştırılır.
        simulated: Simülasyon sonucu (``run_netlist`` sonucu ya da ``LogParser`` sonucu), ``{ölçüm: değer}`` sözlüğü
            ya da adım başına sözlük listesi. Steplenmiş koşumun ortalaması kullanılmaz: ``step`` ile tezgâh
            koşullarına karşılık gelen adım seçilir.
        specs: `check_specs` biçiminde spec'ler; tezgâh değeri cihaz belirsizliği eklenmiş koruma bandıyla sınanır.
        model_uncertainty: ``{ölçüm: U}``, simülasyon tarafının belirsizliği (model toleransı, sayısal fark).
        step: Steplenmiş simülasyonda karşılaştırılacak adım (1'den).

    Returns:
        ``agreement`` (``FAIL`` bir okuma uyuşmazsa, yoksa ``UNVERIFIED`` biri karara varamazsa, yoksa ``PASS``),
        ``agreed``/``disagreed``/``unverified`` sayıları, ``spec_verdict`` (spec'li okuma yoksa ``None``) ve
        ``results``. Her sonuçta okumanın alanları, ``bench``, ``simulated``, ``difference`` (tezgâh - simülasyon),
        ``relative`` (farkın |simülasyon|'a oranı; simülasyon 0 ise ``None``), ``allowed`` (U_tezgâh + U_model),
        ``status``; karara varılamayanda ``reason``; spec'li okumada ``spec_status`` ve ``spec`` (o satırın
        `check_specs` sonucu).
    """
    table = _steps(simulated, step)
    model_u = _model_uncertainty(model_uncertainty)
    folded_specs = {str(k).casefold(): v for k, v in (specs or {}).items()}
    results: List[Dict[str, Any]] = []
    for reading in readings:
        key = reading.name.casefold()
        row: Dict[str, Any] = {**asdict(reading), "bench": reading.value}
        sim = table.get(key)
        sim_value = (float(sim) if isinstance(sim, (int, float)) and not isinstance(sim, bool) and math.isfinite(sim)
                     else None)
        row["simulated"] = sim_value
        if sim_value is None:
            row.update(status="UNVERIFIED", reason="simülasyonda bu ölçüm yok ya da LTspice hesaplayamadı: netliste "
                                                   "aynı adla bir .meas ekleyin")
        else:
            difference = reading.value - sim_value
            known = [u for u in (reading.uncertainty, model_u.get(key)) if u is not None]
            allowed = sum(known)
            row.update(difference=difference, relative=difference / abs(sim_value) if sim_value else None,
                       allowed=allowed)
            if not known:
                row.update(status="UNVERIFIED", reason="tezgâh ya da model belirsizliği verilmedi: sıfır belirsizlikle "
                                                       "her fark uyumsuzluk olurdu, karar verilmedi")
            else:
                row["status"] = "PASS" if abs(difference) <= allowed else "FAIL"
        spec = folded_specs.get(key)
        if spec is not None:
            guarded = dict(spec)
            if reading.uncertainty:
                own = guarded.get("uncertainty")
                own_value = parse_spice_value(own.strip()) if isinstance(own, str) else (own or 0.0)
                guarded["uncertainty"] = float(own_value) + reading.uncertainty
            report = check_specs([{reading.name: reading.value}], {reading.name: guarded})
            row.update(spec_status=report["verdict"], spec=report["results"][0])
        results.append(row)
    statuses = [row["status"] for row in results]
    spec_statuses = [row["spec_status"] for row in results if "spec_status" in row]
    return {
        "agreement": _overall(statuses),
        "agreed": statuses.count("PASS"),
        "disagreed": statuses.count("FAIL"),
        "unverified": statuses.count("UNVERIFIED"),
        "spec_verdict": _overall(spec_statuses) if spec_statuses else None,
        "results": results,
    }


def bench_table(comparison: Mapping[str, Any], unit: str = "", scale: float = 1.0, decimals: int = 3,
                caption: str = "") -> Any:
    """`compare_bench` sonucundan `SimulationReport` tablosu: her okuma bir satır, tezgâh ve simülasyon yan yana."""
    from .report import Column, Table

    columns = [Column("bench", "Tezgâh", unit, scale, decimals), Column("simulated", "Simülasyon", unit, scale, decimals),
               Column("difference", "Fark", unit, scale, decimals), Column("allowed", "İzin (U)", unit, scale, decimals)]
    rows: List[Tuple[str, Mapping[str, Optional[float]]]] = []
    for row in comparison["results"]:
        label: str = f"{row['name']} ({row['conditions']})" if row.get("conditions") else row["name"]
        rows.append((label, {c.key: row.get(c.key) for c in columns}))
    return Table(columns, rows, caption=caption or "Tezgâh ölçümü ile simülasyon; fark = tezgâh - simülasyon")


_DECISION = {"PASS": ("good", "Simülasyonla uyumlu"), "FAIL": ("critical", "Simülasyonla uyuşmuyor"),
             "UNVERIFIED": ("warn", "Karar verilemedi")}


def bench_study(comparison: Mapping[str, Any], study_id: str = "bench", title: str = "Donanımda ölçülenler",
                question: str = "", unit: str = "", scale: float = 1.0, decimals: int = 3) -> Any:
    """
    `compare_bench` sonucundan `SimulationReport` bölümü (``report.add_study(bench_study(...))``): tablo, karar ve her
    okumanın cihaz/tarih/kayıt bilgisi ile karara varılamayan ya da uyuşmayan okumaların nedeni.
    """
    from .report import Decision, Study

    status, label = _DECISION[comparison["agreement"]]
    text = (f"{comparison['agreed']} okuma simülasyonla uyumlu, {comparison['disagreed']} uyuşmuyor, "
            f"{comparison['unverified']} için karar verilemedi.")
    if comparison.get("spec_verdict"):
        text += f" Tezgâh değerlerinin spec kararı: {comparison['spec_verdict']}."
    notes = []
    for row in comparison["results"]:
        where = f"{row['name']} ({row['conditions']})" if row.get("conditions") else row["name"]
        facts = ", ".join(f"{k} {row[k]}" for k in ("instrument", "date", "source") if row.get(k))
        if row["status"] == "FAIL":
            notes.append(f"{where}: fark {row['difference']:.6g}, izin verilen {row['allowed']:.6g}" +
                         (f" ({facts})" if facts else ""))
        elif row["status"] == "UNVERIFIED":
            notes.append(f"{where}: {row['reason']}" + (f" ({facts})" if facts else ""))
        elif facts:
            notes.append(f"{where}: {facts}")
    return Study(
        id=study_id, title=title,
        question=question or "Tezgâhta ölçülen değerler simülasyonla belirsizlikleri içinde uyuşuyor mu?",
        method=("Her okuma aynı adlı .meas sonucuyla karşılaştırıldı: |tezgâh - simülasyon| <= U_tezgâh + U_model ise "
                "uyumlu (belirsizlikler doğrusal toplanır, sınır dahil); belirsizlik verilmeyen okumada karar "
                "verilmedi. Tezgâh değerleri ölçümdür, simülasyon değerleri modeldir."),
        table=bench_table(comparison, unit, scale, decimals),
        decision=Decision(status, label, text),
        notes=notes,
    )
