# Kullanım Kılavuzu

İngilizce çevirisi: [GUIDE.md](GUIDE.md).

ltspice-llm'in ayrıntılı başvuru belgesi: özellikler, API örnekleri, performans ölçümleri, kilitlenme koruması, testler ve bilinen sınırlamalar. Kısa tanıtım için [README](../README.md).

---

## 🚀 Özellikler

1. **Headless Yürütme:**
   - LTspice'ı grafik arayüzsüz (`-b`) arka planda çalıştırır. Bir simülasyon, LTspice süreç başlatma süresi dahil, ölçülen makinede (LTspice 26.1.1) yaklaşık **0,7 sn** sürer.
   - LTspice'ı sırayla `executable_path` argümanı, `LTSPICE_EXE` ortam değişkeni, `PATH` ve bilinen kurulum konumlarında (Windows, macOS) arar.
   - Zaman aşımında yalnızca kendi başlattığı LTspice sürecini (ve çocuklarını / süreç grubunu) sonlandırır; açık olan diğer LTspice pencerelerine dokunmaz.
   - `.raw` biçimi varsayılan olarak **ikili (binary)**'dir (`raw_format="auto"`). Ölçülen 500 kHz senkron buck devresinde ikili biçim ASCII'ye göre simülasyonu **3-4x**, ayrıştırmayı **18x** hızlandırır ve `.raw` dosyasını **6x** küçültür (39,2 MB → 6,8 MB); ölçüm değerleri ~1e-5 bağıl farkla örtüşür. ASCII (`raw_format="ascii"`) yalnızca `.raw`'ı elle incelemek için gerekir ve `.step` ile çalışmaz (spicelib steplenmiş ASCII okuyamaz).

2. **Gelişmiş Çıktı Ayrıştırma (Parsers):**
   - **LogParser:** Çoklu kodlama (UTF-8, UTF-16, CP1252) desteği ile `.meas` ölçümlerini, `.op` çalışma noktalarını ve derleyici/sözdizimi hatalarını yakalar. Hiçbir adımda sonuç üretemeyen ölçümler (`Measurement "x" FAIL'ed`) `failed_measurements` alanında ve `warnings` içinde bildirilir; sessizce kaybolmaz.
   - **RawParser (LLM İçin Optimize):** `.raw` dosyalarındaki veri noktalarını min, max, RMS, peak-to-peak ve 15 noktalı trend önizlemesi olarak sıkıştırır. Steplenmiş dosyalarda ilk 3 adım ayrı ayrı özetlenir (`"V(out) [step 2]"`).

3. **Görselleştirme (Bode & Zaman Alanı & Multimodal):**
   - Matplotlib ile zaman alanı dalga formlarını ve **çift panelli (Kazanç dB + Faz) Bode diyagramlarını** PNG veya **Base64** olarak üretir (`plot_to_base64`, `plot_bode_to_base64`; araçlarda `include_image_base64=true`). Steplenmiş simülasyonlarda adımlar aynı grafiğe bindirilir.
   - Bode yalnızca `.ac`, dalga formu aracı yalnızca `.tran`/tarama analizleri için çalışır; yanlış analiz türünde açıklayıcı hata döner.

4. **LLM Function Calling / Tool Desteği (10 araç):**
   - `create_or_replace_circuit`, `modify_parameters`, `plot_transient_waveforms`, `plot_bode_diagram`, `get_circuit_netlist`, `list_circuits`, `quantize_parameters`, `diagnose_circuit_issue`, `optimize_parameter`, `search_ltspice_reference`.
   - Şemalar `get_ltspice_tool_schemas(format=...)` ile `generic`, `openai`, `anthropic` ve `gemini` biçimlerinde alınır. Biçimler sağlayıcı dokümantasyonuna göre üretilir, canlı API üzerinde otomatik test edilmez.
   - Araç argümanları sözlük veya JSON metni olabilir (OpenAI argümanları metin olarak gönderir).
   - Genişletilmiş küme (`include_extended=True`) tasarım araçlarına ek olarak `compare_circuits` (iki devrenin netlist ve `.meas` farkı), `export_waveforms_csv` (dalga formlarını CSV'ye yazar), `read_board_trace` (KiCad kartından iz yolu ve parazitik modeli) `analyze_loop_stability` (bir `.ac` koşumundan geri besleme döngüsünün faz ve kazanç payı) ve `verify_specs` (`.meas` sonuçları için sınırlara göre PASS/FAIL/UNVERIFIED) araçlarını içerir; ayrıntı aşağıda "LLM Ajanı Entegrasyonu" bölümünde.

5. **Standart Komponent Kuantalama (E-Series Snapping):**
   - Teorik değerleri (örn: $15.915\text{ k}\Omega, 1.414\text{ nF}$) **E6, E12, E24, E96** serilerine yuvarlar (nearest, floor, ceil) ve sapma analizini sunar.

6. **SPICE Yakınsama Hataları Teşhis Motoru:**
   - *Singular Matrix*, *Time step too small*, *Parallel Voltage Sources*, *Iteration limit reached* hatalarında log'u ve netlisti inceler, sorunlu düğümleri bulur, `.options` önerileri ve otomatik yama sunar. Yama `.end ; yorum` satırından önce eklenir; kullanıcının zaten ayarladığı bir seçenek ezilmez.
   - Seçenekler ADI TROUBLESHOOTING-GUIDE'ın sırasıyla gelir. Geçici rejimde ilk yama ADI örneğindeki üçlüdür (`method=gear itl4=50 cshunt=1f`); sonraki her teşhis netlistte ayarlı olmayan sıradaki tek seçeneği ekler (`abstol` → `gshunt` → `reltol` → `solver=alt`; `maxstep` devreye göre açıkça verilir). DC çalışma noktasında en az agresiften tek tek: `solver=alt` → `abstol` → `reltol` → `gmin` → `gshunt`. Tekil matriste `.options` eklenmez: ADI'ye göre topoloji sorunudur, yama yalnızca boşta düğüme direnç ekler.
   - Log ayrıştırıcısı ölçüm satırını hata sözcüğü aramadan önce tanır: `gain_error`, `temp_warning` gibi ölçüm adları ve `Circuit:` satırı ile "Files loaded:" listesindeki netlist yolu hata ya da uyarı sayılmaz.

7. **Parametrik & Sıcaklık Taraması (.step):**
   - Gerçek LTspice `.step` tablolarını ayrıştırır; `min`, `max`, `mean`, `std`, `range` ve başarısız adım sayısını hesaplar, her satıra adım parametresini (`rv`, `temp`...) ekler. `measurements` içinde `.step`'e bağlı ölçümler **adımların ortalamasıdır**; adım başına değerler `stepped_measurements` içindedir.

8. **Parametre ve Eleman Değeri Güncelleme:**
   - `run_netlist(parameters=...)` ve `modify_parameters` her ad için sırayla: var olan `.param` tanımını günceller, `{ad}` olarak kullanılıyorsa `.param` ekler, aynı adlı **R/C/L (ve yalın V/I) elemanının değerini** değiştirir. Hiçbirine uymayan ad `modify_parameters`'ta hata döner (etkisiz değişiklik sessizce `SUCCESS` sayılmaz).

9. **Görsel Şema (.asc) Desteği ve LTspice Grafik Arayüzü (UI):**
   - Metin netlistleri yerine gerçek görsel şemaları (`.asc`) simüle eder, parametrelerini günceller ve üretir (`AscSchematic`). `.asc` dosyaları LTspice'ın kodlamasıyla (cp1252 / UTF-16LE) okunur ve yazılır; UTF-8 yazılmaz (LTspice UTF-8 `1µ`'yü `1Âµ` = 1 F okur).
   - `adapter.inspect_schematic(path)` şemayı LTspice'ın kendi netlisterıyla (`-netlist`) çevirir ve bağlantısız pinleri (`NC_xx`) ve açık uçlu ağları raporlar. Koordinat hesabıyla üretilen şemaları bununla doğrulayın. `run_sweep` `.asc` şemayı aynı yolla taranabilir netliste çevirir.
   - Dosya yoluyla verilen devre (`run_netlist(path)`, `run_sweep(path, ...)`, `run_batch`'teki yol) LTspice arayüzündeki gibi **kendi klasöründe** koşulur: LTspice göreli `.include`/`.lib` yollarını netlistin klasöründen, sembolleri ve hiyerarşik blokları şemanın klasöründen çözer (ADI SIMULATION-COMMANDS-REFERENCE ".INCLUDE", ".LIB" Search order; SCHEMATIC-REFERENCE "Symbol and Library Search Paths"). Koşum sırasında klasörde `_ltspice_llm_<ad>_<pid>_<iş parçacığı>` adlı geçici bir kopya durur; kopya ve çıktıları (`.log`, `.raw`, `.op.raw`, `.db`, şemadan üretilen `.net`) bitince çalışma alanına `<circuit_name>.*` adıyla taşınır, kaynak dosyaya dokunulmaz. Eskiden kopya çalışma alanında koşuluyordu: tasarımcının model dosyası "File not found" verdi, şemanın yanındaki sembol netlistten uyarısız düştü ve koşum yanlış devreyle başarılı göründü (LTspice 26.1.1; `tests/test_integration_ltspice.py`). Klasöre yazılamazsa koşum çalışma alanında yapılır ve uyarı eklenir. Modelin netlist metni (araç katmanı) her zaman çalışma alanında koşar.
   - Tek bir fonksiyonla (`adapter.open_in_gui(path)`) devreyi LTspice grafik arayüzünde (GUI) açarak bileşen sembollerini, bağlantı hatlarını, etiketleri ve prob ölçümlerini görsel olarak incelemenizi sağlar.

10. **ADI LTspice AI Reference Entegrasyonu:**
    - LTspice 26'nın kurduğu resmî ADI başvuru belgeleri (`%LOCALAPPDATA%\LTspice\reference`) kurulumdan okunur, depoya kopyalanmaz. `ReferenceDocs().search("...")` ve `search_ltspice_reference` aracı ilgili bölümleri döner. Konum `LTSPICE_REFERENCE_DIR` ile değiştirilebilir.
    - `find_model_definitions("LT1001")` bir model/alt devrenin LTspice kütüphanesindeki dosyasını bulur (`.lib LTC.lib`). Eksik model teşhisi bunu kullanarak `.lib` yaması önerir.
    - Belgelerdeki iddialar LTspice 26.1.1'de ölçülerek doğrulandı. Sonuçlar ve bu sırada düzeltilen hatalar (başarısız DC çalışma noktasının SUCCESS görünmesi, `.asc` µ kaybı, `WHEN …=1/sqrt(2)` sonucunun 1.0 okunması vb.) `docs/LESSONS_LEARNED_LTSPICE_REFERENCE.md` belgesinde. Yeniden üretmek için: `python examples/12_ltspice_reference_checks.py` (~15 sn).
    - `.four` sonuçları (`fourier`: THD %, harmonikler), `convreport` zorluk puanları (`convergence`) ve LTspice'ın `.meas` SQLite veritabanı (`db_path`, `read_measure_db`) sonuçlara eklendi.

11. **Simülasyon Raporu (`SimulationReport`):**
    - Simülasyon sonuçlarından tek dosyalık HTML rapor üretir. Rapor her testin sorusunu ve yöntemini, dalga formlarını (satır içi SVG, imleçle değer okuma), ölçüm tablolarını, bileşen etkilerini (önce → sonra, tek değişkenli varyant çiftlerinden), yeni etkileri, koşum güvenilirliğini (logdaki iş parçacığı ve yöntem, uyarılar, Gear çapraz kontrolü) ve varsayımları içerir. Rapordaki her sayı `.meas`/`.raw`'dan gelir; açık ve koyu temada okunur, LTspice gerektirmez.
    - Örnek: `python examples/15_hotplug_damping_validation.py` → `reports/15_hotplug_damping_validation.html`. Proje kuralı gereği her simülasyon süreci böyle bir raporla biter (GEMINI.md).

---

## 📁 Proje Yapısı

```text
ltspice-llm/
├── ltspice_llm/                  # Çekirdek Python Paketi
│   ├── __init__.py               # Dışa aktarılan modüller ve __version__
│   ├── adapter.py                # LTspice yürütme motoru, .asc/.net desteği, open_in_gui
│   ├── cpu_guard.py              # Eşzamanlı LTspice örnekleri için makine geneli iş parçacığı bütçesi
│   ├── events.py                 # Koşum olayları (süreç başına JSON Lines) ve onlardan kurulan canlı durum
│   ├── monitor.py                # Canlı monitör: LTspice koşumlarının ve şemalarının yerel web sayfası
│   ├── monitor_page.py           # Monitörün HTML'i ve betikleri
│   ├── asc_view.py               # .asc şemasını SVG'ye çizer (semboller .asy kütüphanesinden)
│   ├── schematic.py              # LTspice .asc şema oluşturucu (AscSchematic) ve pin dönüşümleri
│   ├── symbols.py                # .asy sembol pinleri (ADI kütüphanesindeki parçalar için get_pin)
│   ├── netlist.py                # LTspice gerektirmeyen netlist metni yardımcıları (.end, .step, analiz regex'leri)
│   ├── parser.py                 # .log (.step tabloları dahil) ve .raw ayrıştırıcıları
│   ├── visualizer.py             # Matplotlib dalga formu & Bode çizici (PNG / Base64)
│   ├── tools.py                  # LLM Tool / Function Calling arayüzleri ve şema biçimleri
│   ├── quantizer.py              # E-serisi komponent kuantalama motoru
│   ├── parasitics.py             # PCB izi, MLCC DC-bias, kablo endüktansı ve takma anı analizi (kaynaklı sabitler)
│   ├── board.py                  # KiCad kart okuyucu: iki pad arasındaki iz yolu ve katman yapısı (salt okunur)
│   ├── diagnostics.py            # SPICE hata ve yakınsama teşhis danışmanı (ADI sorun giderme sırası)
│   ├── reference.py              # ADI LTspice AI Reference araması ve model kütüphanesi indeksi
│   ├── report.py                 # Simülasyon raporu (HTML): sorular, dalga formları, bileşen etkileri, güvenilirlik
│   ├── agent.py                  # Kapalı devre optimizasyon (CircuitOptimizer)
│   ├── compare.py                # İki devrenin netlist ve .meas farkı (tek değişken denetimi)
│   ├── export.py                 # .raw dalga formlarını CSV'ye yazar
│   ├── providers.py              # Anthropic / OpenAI / Gemini mesaj biçimi dönüştürücüleri
│   ├── circuit_agent.py          # LLM araç döngüsü, konuşma geçmişi ve araç günlüğü
│   └── system_prompts.py         # AI Donanım Mühendisi sistem promptu
├── examples/                     # Örnek Senaryolar (01-19)
│   ├── 01_basic_simulation.py             # temel simülasyon ve .meas ölçümleri
│   ├── 02_waveform_plotting.py            # dalga formu grafiği (PNG / multimodal LLM görseli)
│   ├── 03_llm_function_calling_demo.py    # LLM araç çağrısı (tool / function calling)
│   ├── 04_closed_loop_tuning.py           # kapalı döngü parametre optimizasyonu
│   ├── 05_filter_design_walkthrough.py    # araç çağrılarıyla filtre tasarımı (çağrılar betikte sabit)
│   ├── 07_quantization_sweep_and_diagnosis.py  # E serisi kuantalama, sıcaklık taraması, teşhis
│   ├── 08_agent_loop_with_scripted_llm.py # sağlayıcıdan bağımsız araç çağırma döngüsü
│   ├── 10_performance_fast_paths.py       # sinyal budama, run_sweep, run_batch ölçümleri
│   ├── 12_ltspice_reference_checks.py     # ADI referans iddialarının ve düzeltmelerin ölçümle doğrulanması
│   ├── 14_record_flow_fixtures.py         # use case testlerinin yeniden oynattığı gerçek LTspice kayıtları
│   ├── 15_hotplug_damping_validation.py   # takma anı aracının iddiaları LTspice ile ölçülerek + rapor
│   ├── 16_process_and_memory_hardening.py # Çökme, yetim süreç, disk, .raw belleği, .asy pinleri: ölçüm + rapor
│   ├── 17_gemini_review_3.py              # üçüncü Gemini incelemesinin iddiaları, ölçülerek + rapor
│   ├── 18_gemini_review_4.py              # dördüncü Gemini incelemesinin iddiaları, ölçülerek + rapor
│   ├── 19_simulation_to_slides.py         # RC basamak yanıtı -> rapor, GIF ve .pptx (ajan skill'leri)
│   ├── 20_kicad_board_checks.py           # kart okuyucuyu KiCad'in kendi hesabıyla karşılaştırır (KiCad ister)
│   ├── 21_board_trace_to_simulation.py    # karttan okunan iz yolu LTspice'ta: DC düşüm, yük basamağı + rapor
│   ├── kicad_oracle.py                    # KiCad'in Python'unda çalışır: test kartlarını kurar, KiCad'in hesabını kaydeder
│   └── study_helpers.py                   # rapor yolu ve kaydı
├── docs/
│   ├── KILAVUZ.md                         # bu belge: ayrıntılı kullanım kılavuzu
│   ├── LESSONS_LEARNED_PERFORMANCE.md     # performans/kilitlenme çalışmasının dersleri ve kontrol listesi
│   ├── LESSONS_LEARNED_LTSPICE_REFERENCE.md  # ADI LTspice AI Reference: doğrulanan/çürüyen iddialar, bulunan hatalar
│   ├── LESSONS_LEARNED_KICAD.md           # kart okuyucunun KiCad'le karşılaştırması, KiCad'in Python'unun tuzakları
│   ├── MISSION_BRIEF_TEMPLATE.md # Tasarım/doğrulama işi şablonu: .meas eşikleri, özerklik zarfı, kanıt
│   └── references/               # App note / datasheet kataloğu ve indirici (PDF'ler git'e girmez)
├── scripts/
│   ├── check.py                  # Tek kalite kapısı (insan, CI, Claude Code Stop hook'u)
│   ├── flows.py                  # Use case senaryolarının coverage tanığı
│   ├── isolation.py              # Her testi tek başına koşup birbirine dayanan testleri bulur
│   └── mutants.py                # Elle seçilmiş mutantlarla test gücü ölçümü
├── tests/                        # Testler, Hypothesis property testleri, gerçek LTspice log örnekleri (tests/data/)
├── .github/workflows/tests.yml   # CI: scripts/check.py (LTspice gerektirmeyen testler)
├── .github/workflows/release.yml # v* etiketinde paketi kurar, denetler, PyPI'a yayımlar (elle: TestPyPI)
├── interactive_designer.py       # İnteraktif terminal arayüzü (CLI, [G] ile GUI açma)
├── pyproject.toml                # Paket konfigürasyonu (sürüm: ltspice_llm.__version__)
├── CHANGELOG.md
└── README.md
```

---

## 🛠️ Hızlı Başlangıç

### 1. Kurulum

```bash
pip install -e ".[dev]"
```

Düzenlenebilir kurulum, **bulunduğunuz klasörü** gösterir; projeyi taşırsanız yeniden çalıştırın (aksi halde paket başka klasörden `import` edilemez). LTspice farklı bir yerdeyse `LTSPICE_EXE` ortam değişkenini veya `LTSpiceAdapter(executable_path=...)` argümanını kullanın.

### 2. İnteraktif Tasarımcıyı Başlatma (CLI)

```bash
python interactive_designer.py     # veya kurulumdan sonra: ltspice-designer
```

### 3. Temel Simülasyon Örneği

```python
from ltspice_llm import LTSpiceAdapter

adapter = LTSpiceAdapter()

netlist = """* RC Alcak Geciren Filtre
V1 in 0 PULSE(0 5 0 1n 1n 1m 2m)
R1 in out 1k
C1 out 0 1u
.tran 5m
.meas tran v_max MAX V(out)
.meas tran v_tau FIND V(out) WHEN time=1m
.end
"""

result = adapter.run_netlist(netlist, circuit_name="rc_filter")

print(f"Simülasyon Başarılı: {result.success}")
print("Ölçümler (.meas):", result.measurements)
# Çıktı: {'v_max': 3.646, 'v_tau': 3.1606, 'v_tau_at': 0.001}

# LLM'e doğrudan verilebilecek JSON:
print(result.to_llm_dict())
```

`status` değerleri: `SUCCESS` (işlem başarılı), `FAILED` (simülasyon çalıştı ama başarısız oldu; ayrıntı `errors` ve `diagnostics` içinde), `NOT_CONVERGED` (optimizasyon hedefe ulaşamadı), `ERROR` (araç çağrısı yürütülemedi: eksik argüman, bulunamayan devre vb.). LLM'e giden yanıtta `warnings`, `failed_measurements` ve `parameter_changes` alanlarını da okuması gerekir.

---

## 🤖 LLM Ajanı Entegrasyonu (Function Calling)

```python
from ltspice_llm import get_ltspice_tool_schemas, handle_tool_call

tools = get_ltspice_tool_schemas("openai")      # "generic" | "openai" | "anthropic" | "gemini"

# LLM bir tool çağrısı ürettiğinde adaptöre iletin (argümanlar sözlük veya JSON metni olabilir):
response = handle_tool_call(
    "create_or_replace_circuit",
    {"circuit_name": "voltage_divider", "netlist_code": "...", "parameters": {"R1_VAL": "10k"}},
)
# Geri dönen JSON doğrudan LLM'e ToolMessage olarak iletilir.
```

### Sağlayıcıdan bağımsız araç döngüsü

`AutonomousCircuitAgent` hiçbir LLM sağlayıcısına kendisi bağlanmaz ve API anahtarı okumaz. Model çağrısını siz bir fonksiyon olarak verirsiniz; ajan araç çağrılarını yürütür, sonuçları geçmişe ekler ve model araç çağırmayı bırakana kadar döner:

```python
from ltspice_llm import AutonomousCircuitAgent

def llm(messages, tools):
    ...  # kendi istemcinizi çağırın; {"content": str|None, "tool_calls": [{"id", "name", "arguments"}]} döndürün

agent = AutonomousCircuitAgent()
outcome = agent.run("10 kHz alçak geçiren filtre tasarla", llm, max_steps=10)
# {"finished": True, "steps": 4, "final_message": "..."}
agent.tool_log          # yürütülen her aracın ad, argüman, durum ve süresi
agent.get_history()     # sağlayıcıdan bağımsız mesaj geçmişi (add_user_message / add_assistant_message / add_tool_result)
```

Çalışan bir örnek için bkz. [examples/08_agent_loop_with_scripted_llm.py](../examples/08_agent_loop_with_scripted_llm.py).

Geçmişi sağlayıcı biçimine çevirmek için `ltspice_llm.providers`: `to_anthropic` (`system`, `messages`), `to_openai` (`messages`), `to_gemini` (`system_instruction`, `contents`); yanıtı ajan biçimine `from_anthropic`, `from_openai`, `from_gemini` (sözlük ya da SDK nesnesi). Grafik araçlarının `image_base64`'ü geçmişe metin olarak girmez, mesajın `images` alanında durur ve dönüştürücüler onu sağlayıcının görsel bloğuna çevirir (Anthropic `image`, OpenAI araç mesajlarından sonra `image_url`, Gemini `inlineData`). Biçimler sağlayıcı belgelerinden; canlı API'yle otomatik test edilmez.

Claude ile eksiksiz döngü (model kimliği, `effort`, reddedilen istek için `fallbacks`): [README.tr.md, "Yapay zekâ ile kullanım"](../README.tr.md#yapay-zekâ-ile-kullanım). Dikkat edilecekler:

- Claude Opus 5.5 ve Fable 5.1'de düşünme hep açıktır ve düşünme blokları konuşmaya bağlıdır ("preserved thinking"): her istek önceki turları değiştirmeden taşımalıdır; geçmişi düzenlenmiş istek 2026-08-31'den sonra açılan hesaplarda 400 alır (Anthropic Claude API belgeleri). `from_anthropic` metin ve araç çağrısı dışında blok içeren turu (`thinking`, `fallback` ...) `anthropic_content` alanında olduğu gibi saklar, ajan bu alanı geçmişte tutar ve `to_anthropic` turu aynen geri yollar. Eskiden düşünme blokları her turda atılıyordu: istek reddedilmez ama model önceki turların akıl yürütmesini göremez (belge bunu kalıcı bir desen değil, tek seferlik kurtarma sayar).
- `fallbacks` ile Claude isteği reddederse API onu başka bir Claude modelinde yeniden dener; yanıtta bir `fallback` bloğu olur. Akışlı yanıtta model çıktının ortasında değişirse `from_anthropic` son `fallback` bloğundan önceki thinking, redacted_thinking ve tool_use bloklarını geri göndermez ve sınırdan önceki araç çağrısını ajana vermez; metin ve sınırdan sonrası aynen gider (Anthropic belgeleri, "Echoing fallback turns back"). Akışsız yanıtta reddedilen yarım çıktı hiç gelmez.
- `tools` listesini bir kez kurun: konuşma ortasında değişen araç listesi de önceki düşünme bloklarını geçersiz kılar.
- Ajanın varsayılan sistem istemi Türkçedir; `AutonomousCircuitAgent(system_prompt=CIRCUIT_DESIGNER_SYSTEM_PROMPT_EN)` İngilizce çevirisini verir. Araç açıklamaları ve araç sonuçlarındaki mesajlar istemden bağımsız olarak Türkçedir.
- Genişletilmiş araçlar için ajanı `include_extended=True` ile kurun ve API'ye `get_ltspice_tool_schemas("anthropic", include_extended=True)` verin.

Genişletilmiş araçlar (`include_extended=True`): şema çizimi, iz parazitikleri, takma anı, SOA/derating, Monte Carlo, birden çok parametreyi birden çok `.meas` hedefine Nelder-Mead ile ayarlayan `optimize_parameters`, iki devreyi karşılaştıran `compare_circuits`, dalga formlarını dosyaya yazan `export_waveforms_csv`, KiCad kartından iz yolu okuyan `read_board_trace` geri besleme döngüsünün faz ve kazanç payını veren `analyze_loop_stability` ve `.meas` sonuçlarını sınırlarla karşılaştıran `verify_specs`.

### İki devreyi karşılaştırma

Bir ölçüm farkı ancak iki devre arasında tek değişken değiştiyse o değişkene atfedilebilir. `compare_circuits` aracı çalışma alanındaki simüle edilmiş iki devrenin netlist farkını ve ortak `.meas` sonuçlarının farkını verir. Aynı işi Python'dan `compare_netlists` ve `compare_measurements` yapar.

```python
from ltspice_llm import handle_tool_call

handle_tool_call("create_or_replace_circuit", {"circuit_name": "before", "netlist_code": netlist})
handle_tool_call("create_or_replace_circuit",
                 {"circuit_name": "after", "netlist_code": netlist.replace("R1 in out 1k", "R1 in out 2k")})
result = handle_tool_call("compare_circuits", {"circuit_a": "before", "circuit_b": "after"})
# result["changes"]: [{"kind": "element", "name": "R1", "a": "R1 in out 1k", "b": "R1 in out 2k"}]
# result["single_variable"]: True
# result["measurements"]: her ortak ölçüm için a, b, delta, relative_change_percent, same_definition
```

- `changes`: değişen değişkenler (`element`, `param`, `option`, `analysis`, `model`, `directive`). Başlık, yorum, boşluk, satır sırası, büyük/küçük harf, `.end` sonrası, `.save` ve adaptörün eklediği `.options threads` satırı fark sayılmaz. R, C ve L değerleri ile `.param` ve `.options` değerleri sayı olarak karşılaştırılır (`1k` = `1000`; `1M` mili, `1Meg` megadır); öbür alanlar metin olarak karşılaştırılır. `GND` `0` ile aynı düğüm, `µ` `u` ile aynı sonektir. Adsız direktifler (`.ic`, `.lib`, ...) satır satır karşılaştırılır: sıraları fark değildir, ama iki kez geçen satır iki kez sayılır.
- `single_variable`: tam olarak bir değişken değiştiyse `true`. Birden çok değişken değiştiyse ya da netlistler aynıysa `warnings` bunu söyler.
- `measurements`: ortak ölçümler. `delta = b - a`, `relative_change_percent = (b - a) / |a| * 100`; `a` sıfırsa yüzde `null`'dur. Değerler yuvarlanmaz. `same_definition` `false` ise ölçümün `.meas` tanımı iki devrede farklıdır ve iki değer aynı şeyi ölçmez. Listeler logların sırasını korur: `measurements` ve `only_in_a` a devresininkini, `only_in_b` b devresininkini.
- Steplenmiş (`.step`) koşum karşılaştırılmaz: ölçümleri adımların ortalamasıdır. Karşılaştırılacak her durumu ayrı `circuit_name` ile koşun.

### Dalga formlarını CSV'ye aktarma

```python
from ltspice_llm import LTSpiceAdapter, export_waveforms_csv

run = LTSpiceAdapter().run_netlist(netlist, circuit_name="rc", treat_as_text=True)
info = export_waveforms_csv(run.raw_path, "rc.csv", ["V(out)"])
# info: {"csv_path": "rc.csv", "rows": ..., "columns": ["time", "V(out)"], "steps": 1, "analysis": "tran"}
export_waveforms_csv(run.raw_path, "rc_comma.csv", delimiter=";", decimal=",")  # ondalık virgül kullanan bölge ayarı
```

- İlk sütun X eksenidir (`time`, `frequency` ya da `.dc` kaynağının adı); `.op` sonucunda eksen sütunu yoktur. Tstart'ı sıfırdan büyük `.tran`'da zaman mutlaktır.
- Değerler yuvarlanmaz: her hücre, sayının kaydedildiği türde geri okunan en kısa yazımıdır (LTspice'ın varsayılan `.raw`'ında izler float32, zaman float64).
- `.ac` izleri `re(V(out))` ve `im(V(out))` sütunlarına yazılır. Steplenmiş koşumda ilk sütun `step`'tir (LTspice logundaki gibi 1'den başlar).
- `export_waveforms_csv` aracı dosyayı çalışma alanına `<circuit_name>.csv` olarak yazar ve yalnız dosya yolunu, satır sayısını ve sütun adlarını döndürür (veri modele gitmez); `delimiter` için `"tab"` da kabul eder. `remove_circuit` ve `cleanup_workspace` bu dosyayı da siler.

### Geri besleme döngüsünün faz ve kazanç payı

Döngüyü seri bir AC kaynağıyla açın (Middlebrook gerilim enjeksiyonu): `Vinj x y AC 1`'de `x` kaynağın döngüye sürdüğü düğüm, `y` döngünün geri döndüğü düğümdür. Kaynağı düşük empedanslı bir çıkışla yüksek empedanslı bir giriş arasına koyun; yoksa ölçülen oran döngü kazancı değildir. İki düğümü de kaydeden bir `.ac` analizi koşun.

```python
from ltspice_llm import LTSpiceAdapter, raw_loop_margins, stability_margins

run = LTSpiceAdapter().run_netlist(netlist, circuit_name="loop", treat_as_text=True)
info = raw_loop_margins(run.raw_path, loop_input="x", loop_output="y")
# info: {"loop_gain": "-V(y)/V(x)", "steps": [{"step": 1, "crossover_hz": ..., "phase_margin_deg": ...,
#        "phase_crossover_hz": ..., "gain_margin_db": ..., "gain_crossovers": [...], "phase_crossovers": [...],
#        "warnings": [...]}]}
margins = stability_margins(freq_hz, loop_gain)  # kendi karmaşık T(jω) örneklerinizde aynı hesap
```

- Döngü kazancı `T = -V(y)/V(x)`. Kazanç geçişi `|T| = 1` olan yerdir; faz payı orada `180° + ∠T`, (-180°, 180°] aralığında. Faz geçişi `T`'nin negatif gerçel ekseni kestiği yerdir; kazanç payı orada `-20·log10|T|`. dB ve faz log f'e göre doğrusal aradeğerlenir.
- Bütün geçişler listelenir. Başlık değerleri karamsar olanlardır: en küçük faz payı ve 0 dB'ye en yakın kazanç payı. `|T|` 1'i birden çok kez keserse `warnings` payların tek başına kararlılığı göstermediğini söyler (Nyquist eğrisine bakın). Taranan aralıkta geçiş yoksa değer `null` olur ve `warnings` nedenini söyler.
- Steplenmiş koşum adım başına bir sonuç verir (CSV dışa aktarımındaki gibi 1'den başlar); `params` o adımın parametre değerlerini `.log`'dan, LTspice'ın koştuğu sırayla verir (ör. `{"kloop": 4.0}`).
- `analyze_loop_stability` aracı aynısını model için yapar (genişletilmiş küme). Testler onu, payları kapalı biçimde bilinen üç kutuplu bir döngünün LTspice koşumuna karşı denetler.
- Uçtan uca örnek: [examples/22_loop_stability_capacitive_load.py](../examples/22_loop_stability_capacitive_load.py) kapasitif yükün op-amp izleyicinin faz payını ne kadar düşürdüğünü ve yalıtım direncinin onu nasıl geri kazandırdığını ölçer, sonucu adım yanıtındaki aşmayla karşılaştırır.

### Otomatik FRA (LTspice 26.2)

LTspice 26.2 döngüyü kendisi açıp ölçebilir. Döngüye bir FRA cihazı `@1 out in` koyun (`out` düşük empedanslı, `in` yüksek empedanslı taraf) ve tek analiz komutu `.fra` olsun. Anahtarlamayan devre 1 Hz - 1 GHz arasında küçük sinyal AC ile, anahtarlamalı dönüştürücü oturduktan sonra zaman tanımında ölçülür. Sözdizimi: ADI CIRCUIT-ELEMENTS-REFERENCE "Frequency Response Analyzer".

```python
from ltspice_llm import LTSpiceAdapter, fra_margins

run = LTSpiceAdapter().run_netlist(netlist, circuit_name="buck", treat_as_text=True)
for entry in run.fra:
    # {"instance": "@1", "source": "bode", "crossover_hz": ..., "phase_margin_deg": ..., "gain_margin_db": ...,
    #  "phase_crossover_hz": ..., "not_measured": [...], "problems": [...], "bode_raw": ".../buck.fra_1.raw", ...}
    if entry["bode_raw"]:
        margins = fra_margins(entry["bode_raw"])  # Bode dosyasından, tam çözünürlükle
```

- Log satırı yuvarlar: faz payını 0,1°'ye, frekansı 1 kHz altında 0,1 Hz'e, kHz'de 1 Hz'e, üstünde 1 kHz'e (LTspice "Megahertz" yazar, MHz ya da GHz yazmaz). `fra_margins` payları `<devre>.fra_<cihaz>.raw`'dan yeniden hesaplar. LTspice'ın `gain_1` izi -T'dir, döngü kazancı `T = -gain_1`; ADI'nin LTC3306A örneğinde sonuç LTspice'ın kendi değerleriyle örtüşür.
- Ölçülmeyen pay sonuçta yoktur, nedeni `not_measured`'dadır ("Gain Margin not measured (phase does not cross 0 degrees)"). Cihazın hataları `problems`'tadır. FRA cihazı olmayan koşum başarısız sayılır; LTspice çıkış kodu 0 döner ve `Error:` öneki yazmaz. Hiçbir şey analiz etmeyen cihaz (`delay`'i `Tstop`'tan sonra) uyarı verir, Bode dosyasında nokta yoktur.
- Steplenmiş koşum cihaz başına sonuç satırı yazmaz: her adımın payı LTspice'ın `PhaseMargin_1`/`GainMargin_1` tablosundan gelir (`"source": "step_table"`, `step` ve `params` ile). Bode dosyası da steplenmiştir, `fra_margins` onu reddeder.
- Empedans cihazı (`zm`) pay satırı yazmaz; `fra_margins` `impedance_<cihaz>` izini reddeder.
- `analyze_loop_stability` aracı düğüm verilmezse koşumun `.fra_*.raw` dosyalarını okur, düğüm verilirse yukarıdaki `.ac` yöntemini kullanır.
- `.fra` ile birlikte `.tran` ya da `.ac` "More than one analysis specified." hatası verir.
- Testler LTspice 26.2.1 loglarıyla: kapalı biçimle sınanan üç kutuplu döngü, ADI'nin LTC3306A örneği ve bütün hata biçimleri ([tests/test_fra.py](../tests/test_fra.py)).
- Uçtan uca örnek: [examples/24_fra_loop_gain.py](../examples/24_fra_loop_gain.py) FRA'yı, `.ac` yöntemini ve kapalı biçimi karşılaştırır; ADI'nin LTC3306A örneğinde `.fra savestate` / `loadstate`'i ölçer.

### Sonuçları spec'lerle doğrulama

Devrenin çalışıp çalışmadığına sayılara bakarak değil, önceden yazılmış sınırlarla karar verilir. `check_specs` `.meas` sonuçlarını `min`/`max` sınırlarıyla karşılaştırır; `verify_specs` aracı aynısını model için simüle edilmiş bir devrenin logundan yapar (genişletilmiş küme).

```python
from ltspice_llm import check_specs

specs = {"v_out": {"min": 3.2, "max": 3.4, "uncertainty": 0.01, "source": "<requirement or datasheet page>"},
         "t_settle": {"max": "1m", "source": "<requirement or datasheet page>"}}
report = check_specs([run.measurements], specs)
# report: {"verdict": ..., "passed": ..., "failed": ..., "unverified": ..., "steps": 1, "warnings": [],
#          "results": [{"name": "v_out", "status": ..., "min": 3.2, "max": 3.4, "source": "...", "worst_value": ...,
#          "worst_step": 1, "margin": ..., "uncertainty": 0.01, "failed_steps": []}, ...]}
```

- Sınırlar dahildir. `margin` en yakın sınıra uzaklıktır: içeride sıfır ya da pozitif, dışarıda ihlalin büyüklüğü kadar negatif.
- Steplenmiş koşumda her adım sınanır ve en kötü adım raporlanır: koşumun `measurements`'ı adımların ortalamasıdır, sınırı aşan bir adımı gizlerdi.
- Logda olmayan ya da LTspice'ın hesaplayamadığı (`FAIL'ed`) ölçüm `UNVERIFIED`'dır ve o zaman karar `PASS` olamaz. Bir spec kaldıysa karar `FAIL`, yoksa doğrulanamayan varsa `UNVERIFIED`'dır.
- `uncertainty` (ölçümün biriminde) her sınırın iki yanında koruma bandıdır, JCGM 106:2012'ye göre (8.3.2 korumalı kabul, 8.3.3 korumalı ret; yerel kopya `docs/references`, `jcgm-106-2012`): sınıra belirsizlikten yakın sonuç ne kabul ne ret, `UNVERIFIED`'dır. Belirsizlik verilmezse karar düz karşılaştırmadır.
- `source` sınırın nereden geldiğini söyler (gereksinim, datasheet sayfası); kaynağı olmayan spec `warnings`'te listelenir.
- `numerical_check` ile araç devreyi iki kez daha koşar, `reltol=1e-4` ile ve Gear ile, sıkıştırma kapalı (`plotwinsize=0`), ve her ölçümün en büyük değişimini koruma bandına ekler. `reltol` bir doğruluk garantisi değildir; çözücü ayarının etkisi varsayılmaz, ölçülür. Yeniden koşum başarısızsa ya da logunda Gear görünmüyorsa spec doğrulanamaz.
- Köşeler: tek koşum tolerans, sıcaklık ve besleme köşeleri hakkında bir şey söylemez. Bu yüzden araç yalnız tek koşum sınandıysa uyarır (bir spec zaten kaldıysa uyarmaz). Köşeleri `.step` ile ya da `simulate_monte_carlo` ile koşun. Her sonuç en kötü adımının `.step` değerlerini logdan okuyup `worst_params`'ta verir.
- Önce modeli doğrulayın. `model_specs` modelin kendisi için aynı biçimde sınırlar alır ve onu datasheet'ine karşı sınar, örneğin op-amp'ın GBW'sini ya da regülatörün dropout'unu. Bu sınırlar `model_circuit`'te ölçülür (varsayılan olarak aynı devre). Hepsi geçmezse tasarımın `PASS` sonuçları `UNVERIFIED` olur, çünkü kimsenin sınamadığı bir modele dayanırlar; `FAIL` kalır. Kodda `require_model(report, model_report)` aynısını yapar.

### Tezgâh ölçümünü simülasyonla karşılaştırma

Simülasyon ölçüm değildir: rapor donanımda ölçülecekleri listeler. O ölçümler gelince `compare_bench` her okumayı aynı
adlı `.meas` sonucunun yanına koyar ve `check_specs`'in kurallarıyla karar verir. |tezgâh - simülasyon| <=
U_tezgâh + U_model ise okuma uyumludur (belirsizlikler doğrusal toplanır, sınır dahil). Hiç belirsizlik verilmemişse
karar yoktur (UNVERIFIED): sıfır belirsizlikle her fark uyumsuzluk olurdu. `specs` verilirse tezgâh değeri sınırlarla
da sınanır; cihazın belirsizliği koruma bandına eklenir.

```python
from ltspice_llm import BenchReading, bench_study, compare_bench, load_bench_readings

readings = load_bench_readings("bench.csv")  # name,value,unit,uncertainty,conditions,instrument,date,source
# ya da: [BenchReading("ripple", 0.018, "V", uncertainty=0.001, conditions="VIN 12 V, 2 A", instrument="LAB-42")]
result = adapter.run_netlist(netlist, circuit_name="buck")
comparison = compare_bench(readings, result, specs={"ripple": {"max": 0.030, "source": "R-12"}},
                           model_uncertainty={"ripple": "2m"})
comparison["agreement"], comparison["spec_verdict"]  # PASS / FAIL / UNVERIFIED
report.add_study(bench_study(comparison, unit="mV", scale=1e-3))  # "Donanımda ölçülenler" bölümü
```

Tezgâh değerleri cihazın ya da tablonun dışa aktardığı düz sayılardır; SPICE çarpanı okunmaz (`1M` SPICE'ta mili,
laboratuvar notunda çoğunlukla mega). `;` ile ayrılmış CSV'de (Türkçe Excel) ondalık ayraç virgüldür. Steplenmiş
koşumda `step` tezgâh koşullarına karşılık gelen adımı seçer; adım ortalaması kullanılmaz.

### Karttan iz yolu okuma (KiCad)

İki parça arasındaki bakır izin uzunluğu elle girilmez, KiCad kart dosyasından okunur. `read_kicad_board` dosyayı yalnız okur ve KiCad'in kurulu olmasını gerektirmez; `trace_path` iki pad arasındaki en kısa iz yolunu bulur; `parasitics` her parçayı kartın katman yapısındaki dielektrik kalınlığı, bağıl geçirgenlik ve bakır kalınlığıyla R/L/C'ye çevirir. `read_board_trace` aracı aynı işi modele yaptırır (genişletilmiş küme).

```python
from ltspice_llm import inject_board_path_into_netlist, read_kicad_board

board = read_kicad_board("kart.kicad_pcb")
path = board.trace_path("U3.2", "C5.1")  # aynı netteki iki pad, "REF.PAD" biçiminde
model = path.parasitics()                # H, er ve bakır kalınlığı kartın katman yapısından
netlist = inject_board_path_into_netlist(netlist, "vreg", "vdd", model)
# path.to_dict(): parça parça katman, genişlik, uzunluk, izin altındaki dönüş düzleminin örtme oranı, katman geçişleri
# board.summary(): dosya adı, SHA-256, revizyon, katman yapısı (rapora girer)
```

- Yol, iki pad arasındaki en kısa iz yoludur; netin toplam iz uzunluğu değildir.
- Bağlantı yalnız bakır dökümden geçiyorsa, yol iç katmandaysa (stripline) ya da bağlantı yönlendirilmemişse `BoardPathError` verilir: uzunluk uydurulmaz.
- Microstrip denklemi izin altında kesintisiz bir dönüş düzlemi varsayar. Her parçanın `plane_coverage` değeri, komşu bakır katmandaki dolu dökümün parçanın ne kadarını örttüğünü söyler.
- Via'lar sayılır ama modellenmez (ideal kısa devre); değerleri `parasitics(via_inductance_h=..., via_resistance_ohm=...)` ile girdi olarak verilebilir.
- Araç kartı çalışma alanında arar; mutlak yol ve `..` yalnız `allow_file_access=True` ile okunur. Okunamayan dosyanın içeriği hata iletisine yansıtılmaz.
- Okuyucu KiCad 10.0.3'ün kendi hesabıyla karşılaştırıldı (`examples/20_kicad_board_checks.py`): iz uzunlukları, pad konumları ve bağlı pad kümeleri aynı çıktı. Ölçümler ve KiCad'in Python'unun tuzakları: `docs/LESSONS_LEARNED_KICAD.md`.
- Uçtan uca örnek: `examples/21_board_trace_to_simulation.py` yolu bir besleme devresine ekler, LTspice'ta DC düşümü ve yük basamağındaki çökmeyi ideal telle karşılaştırarak ölçer ve rapor yazar; kendi kartınız için `--kart` ve `--yol` seçenekleri var.

---

## 📈 Otonom Kapalı Devre Optimizasyon

```python
from ltspice_llm import CircuitOptimizer

res = CircuitOptimizer().optimize_single_parameter(
    base_netlist=netlist,
    circuit_name="rc_opt",
    param_name="R_VAL",          # .param adı veya R/C/L eleman adı
    target_meas_name="v_target",
    target_value=3.50,
    min_param=100.0,
    max_param=5000.0,
    tolerance=0.005,             # %0.5 hata toleransı
)

print(res.converged, res.best_parameters, res.best_value)
print(res.message)               # yakınsamadıysa nedeni (uçlar aynı değer, hedef aralık dışında, simülasyon başarısız...)
# Örnek 04: R_VAL = 827.34 Ω, Ölçülen: 3.5071 V
```

Aynı işlev LLM'e `optimize_parameter` aracı olarak sunulur. Ölçümün parametreyle **monoton** değiştiği varsayılır; tek parametre optimize edilir. Adım başına üretilen geçici dosyalar (`.net/.log/.raw/.db`) varsayılan olarak iş bitince silinir (`cleanup_intermediate=False` ile korunur) ve her çalıştırma benzersiz adlar kullanır.

---

## 🧹 Çalışma Alanı ve Eşzamanlılık

Dosyalar varsayılan olarak `%TEMP%/ltspice_llm_runs` altına `circuit_name`'den türetilen sabit adlarla yazılır (LTspice 26 devre başına bir `.db` önbellek dosyası da bırakır). Temizlemek için:

```python
adapter.remove_circuit("rc_filter")            # tek devrenin tüm dosyaları
adapter.cleanup_workspace(max_age_seconds=86400)   # 1 günden eski çıktılar (0: hepsi), run_batch'in _batch_* dizinleri dahil
adapter.cleanup_workspace(max_total_mb=500)        # en eski koşumlardan başlayarak 500 MB'a in
LTSpiceAdapter(workspace_quota_mb=500)             # her koşumdan sonra otomatik (varsayılan kapalı)
```

Kota, elde tutulan `SimulationResult`'ların dosyalarını silmez. Grafik araçları `.raw`'ı sonradan `circuit_name` ile
okuduğundan varsayılan kapalıdır. Ölçüm: kotasız varsayılan çalışma alanı 9 günde 3,16 GB'a çıktı (%99'u `.raw`).

Windows'ta LTspice süreçleri Python sürecine bağlı bir iş nesnesindedir: Python nasıl biterse bitsin LTspice de
sonlanır, çöken LTspice Windows Hata Bildirimi'ni beklemez ve çökme kodu hata olarak raporlanır
(bkz. [docs/LESSONS_LEARNED_PERFORMANCE.md §10](LESSONS_LEARNED_PERFORMANCE.md)).

Aynı `workspace_dir` içinde aynı `circuit_name`'i eşzamanlı kullanan iki çağrı birbirinin dosyalarını ezer; paralel iş akışlarında her biri için ayrı `workspace_dir` verin. `adapter.run_batch(...)` bunu kendisi yapar: her işe ayrı bir alt dizin açar.

LTspice'ı aynı anda birden fazla kez çalıştırmak (iş parçacıklarından, `run_batch` ile, birden fazla ajan ya da ayrı Python süreçlerinden) **güvenlidir**: kilitlenme koruması varsayılan olarak açıktır ve tüm koşumların çözücü iş parçacıklarını makine genelinde çekirdek sayısıyla sınırlar (bkz. [Performans → Kilitlenme koruması](#-performans)).

### Koşumları tarayıcıda canlı izleme

LTspice arayüzsüz çalıştığı için ne yaptığı ekranda görünmez. Olaylar açıkken her `run_netlist` çağrısı (`run_sweep` ve
`run_batch` içindekiler de) durum değişikliklerini küçük bir JSON Lines dosyasına yazar. Yerel bir sayfa da bunları canlı
gösterir:

```powershell
$env:LTSPICE_LLM_EVENTS = '1'      # simülasyonları koşan kabukta ya da ajanda (Bash: export LTSPICE_LLM_EVENTS=1)
python -m ltspice_llm.monitor      # http://127.0.0.1:8765/   (--open varsayılan tarayıcıda da açar)
```

Adresi VS Code'un Simple Browser'ında (Ctrl+Shift+P → "Simple Browser: Show"), Edge'de ya da Claude masaüstü
uygulamasının tarayıcı bölmesinde açın. Sayfa her saniye yenilenir ve şunları gösterir:

- **Çalışan devreler:**
  - aşama: hazırlanıyor, çekirdek bekliyor, LTspice çalışıyor, takıldı ve yeniden deneniyor, sonuç okunuyor;
  - zaman aşımı sınırına karşı geçen süre ve çözücü iş parçacığı sayısı;
  - büyüyen `.raw`'ın boyutu ve `.raw`/`.log`'un son değişiminden beri geçen süre (takılma bekçisinin izlediği sinyal);
  - LTspice PID'i.
- **Çekirdek bütçesi:** makine geneli bütçeden kiralanan iş parçacığı sayısı.
- **Biten koşumlar:**
  - sonuç, süre ve iş parçacığı sayısı;
  - LTspice logundan okunan `Maximum thread count` ve `method`;
  - ölçüm sayısı ve ilk hata ya da uyarı;
  - tıklanınca logun tamamı.

  Python süreci sonuç yazmadan ölen koşum "yarım kaldı" olarak görünür.

Claude Code'un başlattığı koşumları görmek için kendi `.claude/settings.local.json` dosyanıza (git'e girmez)
`{"env": {"LTSPICE_LLM_EVENTS": "1"}}` yazın. Deponun ortak `.claude/settings.json` dosyası olayları kütüphane gibi
kapalı bırakır. Testler olayları kapatır (`tests/conftest.py`).

Olaylar varsayılan olarak kapalıdır. Her süreç kendi dosyasını `LTSPICE_LLM_EVENT_DIR` altına yazar (varsayılan
`%TEMP%/ltspice_llm_events`). 7 gündür değişmeyen olay dosyaları silinir; klasördeki başka dosyalara dokunulmaz.
Yazılamayan olay sonucu hiçbir zaman değiştirmez. Komut satırından yalnız betiğin yolu yazılır; gizli bilgi
taşıyabilen argümanlar yazılmaz. Olay dosyasındaki bozuk bir satır atlanır, sayfayı bozmaz.
i7-1255U'da (Windows) ölçüm ([examples/23_monitor_and_schematic_checks.py](../examples/23_monitor_and_schematic_checks.py)):
açıkken olay başına 0,5 ms. Makine yüklüyken alınan başka bir koşumda 1,2 ms. Çekirdek bütçesindeki bir koşum 7 olay
yazar. Kapalıyken 0,4 µs. Olay türleri ve sırası `ltspice_llm/events.py`'de belgelenmiştir.

Sunucu yalnızca 127.0.0.1'i dinler. `Host` başlığı yerel adres olmayan isteği reddeder (DNS rebinding) ve yalnızca
olaylarda adı geçen `.log` dosyalarını okur. claude.ai'de yayımlanan bir sayfa (Artifact) bunu canlı gösteremez:
tarayıcı başka kökenden `127.0.0.1`'e giden isteği engeller, sayfa da yerel dosyalara ulaşamaz.

### Şemaları canlı görüntüleme

Aynı sunucu LTspice şemalarını (`.asc`) ikinci sayfasında, **Şemalar**'da (`/sema`) çizer:

```powershell
python -m ltspice_llm.monitor --asc C:\circuits --open    # http://127.0.0.1:8765/sema
```

- `--asc` bir dosya ya da klasör alır (alt klasörler dahil) ve birden çok kez verilebilir. Verilmezse çalışma klasörü ve
  LTspice'ın kendi çalışma klasörü (`%APPDATA%\LTspice.ini`'deki `WorkingDirectory`) izlenir.
- Şunlar da listeye girer:
  - LTspice'ta son açılan şemalar ("Recent Files" listesi; aynı dosyada `[Recent File List]`);
  - bir koşumun netlist dosyası olarak kullandığı şemalar.
- Monitörü yeniden başlatmadan başka bir klasörü izletmek için yolunu (ya da tek bir `.asc`'nin yolunu) listenin
  üstündeki kutuya yapıştırıp "Ekle"ye basın; izlenen klasörün yanındaki × izlemeyi bırakır. Eklenen klasörler
  `%APPDATA%\ltspice_llm\monitor.json`'a yazılır ve monitör bir sonraki açılışta da izler. Bunları yalnız monitörün
  kendi sayfası değiştirebilir: istek sayfanın kökenini ve başka bir sitedeki formun koyamayacağı bir başlığı taşımalı.
- İzlenmeyen bir klasörden LTspice'ta açılan dosya kendiliğinden görünmez. LTspice dosyayı açınca son açılanlar
  listesini diske yazmıyor (ölçüm: açtıktan altı saniye sonra ayar dosyası değişmemişti); klasörü ekleyin.
- Liste en yeniden eskiye sıralıdır. "En son kaydedilen şemayı göster" açıkken sayfa en son kaydedilen şemaya geçer.
- Çizim kayıttan sonraki bir saniye içinde yenilenir: LTspice'ta Ctrl+S ya da `AscSchematic.save` / `write_asc_file`.
  Yakınlaştırma ve kaydırma korunur.
- Tekerlek yakınlaştırır, sürükleme kaydırır, çift tıklama çizimi sığdırır.

`ltspice_llm.asc_view.render_asc(yol)` aynı çizimi SVG metni olarak döner (`standalone=True` kendi açık/koyu tema
stilini ekler). Rapora ya da yayımlanacak bir sayfaya konabilir. Çizimin kuralları:

- **Semboller:** LTspice'ın sırasıyla aranır: şemanın klasörü ve alt klasörleri, LTspice kullanıcı klasörü, ADI
  kütüphanesi. Bulunamayan sembol kesikli kutu olarak çizilir ve uyarıda adı yazılır.
- **Koordinatlar:** döndürme ve aynalama `AscSchematic.get_pin`'inkiyle aynıdır (ADI SCHEMATIC-REFERENCE "Pin
  World-Coordinate Calculation").
- **Etiketler:** öznitelik yazıları sembolle döner ama baş aşağı okunmaz.
- **Yaylar:** başlangıç ışınından bitiş ışınına saat yönünün tersine çizilir. ADI belgesi yönü vermiyor; kütüphanedeki
  bobin ve polarize kondansatör yalnızca bu yönle şeklini alıyor.
- **Kavşak noktaları:** üç ya da daha çok kablo ucunun buluştuğu yere konur; ortasından geçilen kablo iki sayılır.
  LTspice 26.1.1 böyle bir T'yi ve eğik kablonun ortasına inen ucu bağlar, yalnızca kesişen iki kabloyu bağlamaz
  ([examples/23](../examples/23_monitor_and_schematic_checks.py)).
- **Yazı boyutları:** yaklaşıktır.

LTspice 26.1.1 ile gelen 4334 örnek şemanın hepsi hatasız, bozuk SVG'siz ve eksik sembolsüz çiziliyor: şema başına
medyan 17 ms, %99'luk dilim 77 ms (i7-1255U, examples/23).

---

## ⚡ Performans

> Bu çalışmada öğrenilenler, kök neden analizi ve gelecekteki performans işleri için kontrol listesi:
> [docs/LESSONS_LEARNED_PERFORMANCE.md](LESSONS_LEARNED_PERFORMANCE.md).

Aşağıdaki sayıların tamamı bu depodaki kodla, LTspice 26.1.1 ve Windows 11 üzerinde **ölçülmüştür**.
Makine: Intel Core i7-1255U (2 P + 8 E çekirdek, 12 mantıksal işlemci, 15 W), "Balanced" güç planı, AC güç.
Referans devre: 500 kHz senkron buck dönüştürücü, 2 ms `.tran`, 20 ns maksimum adım. Paralellik
kazançları işlemciye çok bağlıdır; masaüstü/iş istasyonu işlemcilerinde daha yüksek olması beklenir.

### Ne gerçekten hızlandırıyor

| Müdahale | Ölçülen kazanç | Durum |
| --- | --- | --- |
| **İkili (binary) `.raw`** (varsayılan) | simülasyon **3,2x**, ayrıştırma **18x**, dosya **5,8x** küçük | Otomatik |
| **`.save` ile sinyal budama** | `.raw` **2,5x** küçük, ayrıştırma **2,4x** | `save_signals=[...]` |
| **`run_sweep`** (LTspice `.step`, tek süreç) | 8 noktalı taramada **1,4-1,9x** | `adapter.run_sweep(...)` |
| **`run_batch`** (çözücü iş parçacıkları otomatik sınırlı) | 12 bağımsız devrede **2,0-2,4x** | `adapter.run_batch(...)` |

Uçtan uca: 9 iterasyonluk gerçek bir optimizasyon döngüsü **20,62 sn / 176,9 MB**'tan
**7,76 sn / 6,2 MB**'a indi (**2,66x hızlı, 28,8x az disk**), bulunan optimum parametre aynı kaldı.

```python
# Parametre taraması: LTspice'in kendi .step'i tek süreçte koşar
res = adapter.run_sweep(netlist, parameter="Lval", values=["10u", "22u", "47u"],
                        save_signals=["V(vout)"])
print(res.step_statistics["vout_pp"])   # min / max / mean / std / range

# Birbirinden bağımsız devreler: eşzamanlı örnekler, çözücü iş parçacıkları otomatik sınırlı
results = adapter.run_batch([
    dict(netlist_content_or_path=net_a, circuit_name="a", treat_as_text=True),
    dict(netlist_content_or_path=net_b, circuit_name="b", treat_as_text=True),
])
```

### Paralel LTspice neden kilitleniyordu?

**Kök neden:** LTspice 26'nın çözücüsü (`Multi-threaded, self-authoring solver`) varsayılan olarak **tüm
mantıksal çekirdekler kadar** iş parçacığı açar (log: `Maximum thread count: 12`). Bu sayı süreç
affinity'sini ve makinedeki diğer yükü yok sayar. Birkaç LTspice örneği aynı anda çalışıp bu iş
parçacıkları aynı anda çekirdek bulamayınca çözücü **CPU yakarak ilerlemeden döner** (livelock): 3 çekirdeğe
sabitlenmiş bir örnek 60 sn'de 176 CPU-saniyesi harcayıp logunu bir satır bile ilerletmedi.

**Düzeltme:** belgelenmemiş `.options threads=N` direktifi çözücünün iş parçacığı sayısını sınırlar
(`.options numthreads` / `nthreads` ise sözdizimi hatasıdır; `OMP_NUM_THREADS` etkisizdir). `run_batch` her
işe `.options threads=çekirdek//örnek` ekler. Tek fark bu direktif olan nedensellik testi:

| Yapılandırma (iş başına normalde ~1 sn) | `threads` varsayılan (12) | `threads` sınırlı |
| --- | --- | --- |
| 8 serbest örnek | **1/24 başarılı**, 23'ü 40 sn'de öldürüldü | **24/24**, 8 iş ~3,6 sn (`threads=1`) |
| 4 örnek, her biri ayrı 3 çekirdeğe sabit | **0/12 başarılı** | **12/12** (`threads=3`) |
| `run_batch` 12 iş, 8 örnek | 5/12 başarılı, 0,27x | **36/36**, 2,1x |

**Kazancın tavanı donanımdır.** i7-1255U hibrit bir işlemcidir: aynı çözücü işi E-çekirdekte P-çekirdeğe
göre **1,95x** yavaş koşuyor ve tüm çekirdekler ortak 15 W bütçeyi paylaşıyor (10 çekirdek yüklüyken P-çekirdek
çözücü süresi 0,53 → 0,73-0,85 sn). Her işi ayrı bir fiziksel çekirdeğe sabitlemek bile teorik tavanı ~3,3x'e
çıkarıyor; `run_batch`'in 2,0-2,4x'i buna yakın.

| 12 işlik yük | 4 örnek × 3 thread | 6 × 2 | 10 × 1 | 12 × 1 |
| --- | --- | --- | --- | --- |
| Hızlanma (en kötü tekrar) | **2,39x** | 2,38x | 1,79x | 1,93x |

Hibrit olmayan bir masaüstü işlemcide sonuç tersine döner. AMD Ryzen 5 5600X (6 çekirdek / 12 mantıksal işlemci),
LTspice 26.2.1, aynı 12 işlik yük, en kötü tekrar: 4 × 3 → 3,06x, 6 × 2 → 3,91x, 12 × 1 → **6,19x**
(`python examples/10_performance_fast_paths.py --scaling`). Varsayılan 4 örnek bu makinede kazancın yarısını bırakır;
çok sayıda bağımsız devrede `run_batch(jobs, max_workers=...)` değerini kendi makinenizde ölçerek seçin.

> Tek bir devrenin parametre taraması için `run_batch` değil **`run_sweep`** kullanın: LTspice'ın kendi
> `.step`'i tek süreçte koşar.

### Kilitlenme koruması

Bu kilitlenme yalnızca `run_batch`'te değil, LTspice aynı anda birden fazla kez çalıştığı **her durumda**
oluşur: kendi iş parçacıklarınızdan `run_netlist` çağırmak, birden fazla ajan, ayrı Python süreçleri. Bu
yüzden koruma adaptörün kendisinde ve varsayılan olarak açıktır (`cpu_guard=True`):

1. **Makine geneli çekirdek bütçesi.** Her koşum başlamadan önce bütçeden çekirdek kiralar ve LTspice'a
   `.options threads=<kiralanan>` verilir. Bütçe, her çekirdek için bir işletim sistemi dosya kilidiyle tutulur;
   dolayısıyla sınır farklı Python süreçleri arasında da geçerlidir. Süreç çökse ya da öldürülse bile kilitler
   işletim sistemi tarafından bırakılır, bütçe asılı kalmaz.
2. **Makineye göre boyut.** Bütçe sürecin gerçekten kullanabildiği çekirdek sayısıdır (affinity maskesi
   okunur; LTspice bunu kendisi yapmaz). `LTSPICE_LLM_CPU_BUDGET=6` gibi bir değerle bu yazılımın LTspice'a
   ayıracağı toplam çekirdek kısılabilir.
3. **Adil paylaşım.** Tek başına çalışan koşum tüm çekirdekleri alır (LTspice varsayılanıyla aynı hız). Sırasını
   beklemek zorunda kalan koşum makineyi kapmak yerine `çekirdek/4` pay ister; böylece çekişmede koşumlar
   güvenli biçimde paralel ilerler. Bütçe doluysa yeni koşum aşırı abone etmek yerine bekler
   (`slot_wait_timeout`, varsayılan `max(60, 2 × timeout)` sn; süre dolarsa açık bir hatayla döner).
4. **Takılma bekçisi.** Korumanın göremediği yükler için (LTspice arayüzünde açık bir simülasyon, başka
   araçlar): çözücünün `.log`/`.raw` dosyaları `stall_timeout` (varsayılan 20 sn) boyunca hiç ilerlemezse koşum
   durdurulur ve `threads=1` ile bir kez yeniden çalıştırılır. Normal koşumlarda bu dosyalar saniyenin altında
   aralıklarla büyür; livelock'ta ise hiç değişmez.

Kullanıcı netlistte `.options threads=N` verdiyse bu değer ezilmez; koşum N çekirdek (en çok sürecin kullanabildiği
kadar) boşalana kadar bekler. LTspice N'yi makinenin mantıksal çekirdek sayısına kırpar; `SimulationResult.solver_threads`
LTspice'ın kullandığı sayıyı bildirir.
Adaptörün eklediği satır `; ltspice_llm:auto-threads` ile işaretlenir, sonraki koşumda güncellenir ve
`get_circuit_netlist` çıktısında gösterilmez.

Gerçek LTspice ile ölçüm (2 ms buck, iş başına normalde ~1 sn, zaman aşımı 40 sn):

| Senaryo | Koruma kapalı | Koruma açık (varsayılan) |
| --- | --- | --- |
| 8 iş parçacığı, her biri ayrı adaptörle `run_netlist` | **1/8 başarılı**, 43 sn | **8/8**, 3,9-6,1 sn (sıralı: 6,7 sn) |
| 4 ayrı Python süreci × 3 eşzamanlı koşum | **0/12 başarılı**, 45 sn | **12/12**, ~10 sn |
| Yalnızca bekçi (koruma kapalı, `stall_timeout=5`) | — | **8/8**; 8 takılma yakalanıp `threads=1` ile kurtarıldı |
| Tek koşum ek maliyeti | 1,101 sn | 1,080 sn |

```python
LTSpiceAdapter()                                  # koruma + bekçi açık (önerilen)
LTSpiceAdapter(stall_timeout=120)                 # çalışma noktası uzun süren çok büyük devreler
LTSpiceAdapter(cpu_guard=False, stall_timeout=None)   # LTspice varsayılan davranışı (önerilmez)
```

### İşe yaramayan `.options` ayarları

Yaygın olarak önerilen bazı SPICE "hızlandırma" seçenekleri bu devrede ölçüldüğünde kazanç vermedi:

| Seçenek | İddia | Ölçülen |
| --- | --- | --- |
| `.options method=gear` | 2-3x hız | **1,07x** (gürültü seviyesi); kaba adımda rezonans genliğini hafif sönümler |
| `.options plotwinsize=0` | Sıkıştırmayı kapatıp hızlandırır | **1,02x**, `.raw` boyutu değişmedi |
| `.options reltol=0.005 trtol=7` | "Doğruluğu bozmadan" 2x | **1,10x**, üstelik ölçüm değerlerini değiştirir |

`method=gear` yine de **yakınsama** sorunlarında değerlidir (teşhis motoru bu amaçla önerir) — ama bir hız
ayarı değildir.

### Optimizasyon döngüsü neden paralelleştirilemiyor?

`CircuitOptimizer.optimize_single_parameter` **ikili arama** yapar: her adımın hangi noktayı deneyeceği bir
önceki adımın sonucuna bağlıdır. Bu yüzden iterasyonlar süreç havuzuna dağıtılamaz. Döngü bunun yerine
her iterasyonda `.meas` sinyalleri dışındaki her şeyi `.save` ile budar (`prune_signals=True`); bağımsız
noktaları aynı anda denemek gerekiyorsa `run_sweep` ile kaba bir tarama yapıp aralığı daraltın.

---

## 🧪 Testleri Çalıştırma

```bash
python -m pip install -e ".[dev]"          # pytest, hypothesis, pytest-timeout, ruff
python scripts/check.py                    # kalite kapısı: .asc bütünlüğü + ruff + LTspice'sız testler (CI de bunu koşar)
python scripts/check.py --full             # aynı kapı, testler LTspice ile (örnekler dahil)
python -m pytest                           # tüm testler; LTspice kurulu değilse ona bağlı olanlar atlanır
python -m pytest -m "not examples"         # LTspice'lı testler, örnekleri uçtan uca koşmadan
python scripts/mutants.py                  # test gücü: elle seçilmiş mutantların hepsi ölmeli
python scripts/flows.py [--full]           # use case senaryoları: coverage tanığı (gcov --gcov-check karşılığı)
python scripts/flows.py --uncovered        # hiçbir testin girmediği fonksiyonlar
python scripts/isolation.py [hedef ...]    # her test tek başına: önceki testin durumuna dayanan testleri bulur
```

Uyarılar hata sayılır ve tek test 120 sn'de kesilir (`pyproject.toml`). `tests/test_properties.py` Hypothesis
property testleridir; `HYPOTHESIS_PROFILE=ci` ile 1000 örnek dener.

**CI neden LTspice koşmuyor?** GitHub Actions işleri yalnız LTspice gerektirmeyen testleri koşar; LTspice'lı kapı (`--full`) geliştiricinin kendi makinesinde koşar. LTspice'ın lisansı (ADI Software License Agreement, LTspice klasöründeki `License.txt`) kurum içi kullanıma izin verir (§1). §4 yazılımı herhangi bir üçüncü tarafa kullandırmayı (time-sharing dahil) ve dağıtmayı yasaklar: kurulum dosyasını önbelleğe ya da artefakta koyan herkese açık bir iş akışı onu dağıtır, GitHub'ın barındırdığı makinelerde koşmak da üçüncü tarafa kullandırma sayılabilir. §5 benchmark ve karşılaştırma sonuçlarının ADI'nin yazılı izni olmadan yayımlanmasını yasaklar; herkese açık bir deponun CI kayıtları herkese açıktır. Bu lisansın bir okumasıdır, hukuki görüş değildir; ADI'nin yazılı izni bunu değiştirir.

| Dosya | LTspice gerekir mi? |
| --- | --- |
| `test_integration_ltspice.py`, `test_integration_reference.py`, `test_adapter.py` | Evet (kurulu değilse atlanır) |
| `test_examples.py` | Kısmen: içe aktarma ve rapor yolu LTspice'sız; örneklerin uçtan uca koşumu (`examples` işareti) LTspice ister |
| Diğerleri (`test_real_logs.py`, `test_parameters.py`, `test_tools_and_agent.py`, `test_visualizer_steps.py`, `test_adapter_platform.py`, `test_interactive_designer.py`, `test_regressions.py`, ...) | Hayır |

**Use case akışı.** `tests/usecases/*.json` netlist simülasyonu, tarama/toplu koşum ve ajan döngüsünün eylemlerini
belgeden (bu kılavuz, GEMINI.md) çıkarır ve her senaryoyu bir teste bağlar. Test koşarken `tests/flowtrace.py`
(`sys.setprofile`, gdb'nin durmayan breakpoint'lerinin karşılığı) `ltspice_llm` çağrılarını kaydeder ve diziyi,
yasak çağrıları ve çağrı sayılarını denetler. Hata ayıklama için gdb yerine `pytest --pdb`, `--trace` ya da
`breakpoint()`.

`tests/data/` altındaki loglar gerçek LTspice 26.1.1 çıktılarıdır; ayrıştırıcıyı sentetik biçimlere değil gerçek çıktıya karşı sınar.

---

## ⚠️ Bilinen Sınırlamalar

- `optimize_single_parameter` tek parametre ve monoton ölçüm içindir; ikili arama sırasal olduğu için iterasyonları paralelleştirilemez. Birden çok parametre ve hedef için `optimize_multi_parameters` (Nelder-Mead) kullanın.
- Paralellik ölçümleri iki makinede (i7-1255U, hibrit 2P+8E; Ryzen 5 5600X, 6 çekirdek / 12 mantıksal işlemci) yapılmıştır; kazanç işlemciye çok bağlıdır (Performans bölümü). `.options threads=N` LTspice'ta belgelenmemiş bir direktiftir; LTspice 26.1.1 ve 26.2.1'de doğrulanmıştır (`examples/12_ltspice_reference_checks.py`), başka sürümlerde davranışı değişebilir.
- Kilitlenme koruması yalnızca bu kütüphane üzerinden başlatılan koşumları (aynı kullanıcı, aynı `LTSPICE_LLM_SLOT_DIR`) koordine eder. LTspice arayüzünde elle başlatılan simülasyonlar ya da başka araçların LTspice koşumları bütçeye dahil değildir; bunlara karşı yalnızca takılma bekçisi devrededir. `open_in_gui` ile açılan LTspice penceresinin iş parçacığı sayısı da kontrol edilemez.
- Takılma bekçisi ilerlemeyi dosya büyümesinden anlar. Çalışma noktası hesabı `stall_timeout`'tan uzun süren çok büyük bir devre yanlışlıkla takılmış sayılıp `threads=1` ile yeniden koşturulabilir (sonuç yine doğrudur, yalnızca yavaşlar); böyle devrelerde `stall_timeout` değerini artırın.
- `save_signals` ile budama yapıldığında `.meas` satırlarında geçen sinyaller otomatik korunur, ancak `.meas` dışında kalan bir sinyali sonradan çizdirmek isterseniz simülasyonu yeniden koşturmanız gerekir.
- AC `.meas` sonuçlarının birimi `.options meascplxfmt`'e bağlıdır: varsayılan (bode) biçimde `mag()` dB, polar/cartesian'da doğrusal döner. Biçimden bağımsız kesin değer için `read_measure_db(result.db_path)` kullanın.
- `inspect_schematic`/`schematic_to_netlist` yerel sembolleri bulabilmek için şemanın geçici bir kopyasını kendi klasörüne yazar ve hemen siler (LTspice 26.1.1'de `-I<yol>` anahtarı çalışmıyor). Klasör yazılamıyorsa kopya çalışma alanında çevrilir ve yalnızca standart semboller çözülür.
- LTspice 26.1.1 ve 26.2.1 arayüzsüz koşumda (`-b`) bulunamayan bir sembolü uyarısız atlar: o eleman netliste girmez, logda iz kalmaz ve koşum başarılı görünür. Dosya yoluyla verilen şema bu yüzden kendi klasöründe koşulur; klasöre yazılamayıp çalışma alanına düşülürse ya da sembol gerçekten yoksa sonuç yanlış devreye aittir. Şüphede `inspect_schematic` kullanın: aynı durumda netlist üretmez ve hata verir.
- `.op` ile `.step` birlikteyken LTspice `.meas`'i adım başına değil adım ekseninde bir kez yazar (26.1.1 logu: `vout: V(out)=6.66666650772 at 1000`; 26.2.1'de de aynı, `examples/12`); adım başına ölçüm için `.tran` ya da `.dc` kullanın.
- AC `.raw` özeti yalnızca genlik (magnitude) verir. Steplenmiş `.raw` özeti ilk 3 adımla, grafikler ilk 8 adımla sınırlıdır.
- macOS (`LTspice.app`) ve `LTSPICE_EXE` ile Linux/Wine desteği koda eklenmiştir ancak bu ortamlarda denenmemiştir; testler yalnızca Windows'ta LTspice 26.1.1 ve 26.2.1 ile çalıştırılmıştır.
- Araç katmanı LLM'in netlistini simülasyondan önce `netlist.file_access_problems` ile denetler (ADI belgelerindeki dosya erişimleri): dosya yazan `.wave`, `.savebias`, `.savestate` ve `.tran ... savestate` reddedilir; `.include`/`.lib`/`.loadstate`, `file=` ve `wavefile=` yalnızca mutlak yol, `~`, `..` ya da ortam değişkeni (`%VAR%`; LTspice 26.1.1 `.include` yolunda açıyor, `examples/12` S3) gösteriyorsa reddedilir. Parametre değerleri uygulandıktan sonraki metin denetlenir. Girdi güvenilirse `handle_tool_call(..., allow_file_access=True)` ya da `AutonomousCircuitAgent(allow_file_access=True)`. `LTSpiceAdapter.run_netlist`'i doğrudan çağıran kod denetlenmez.
- Araç şemalarının OpenAI/Anthropic/Gemini biçimleri sağlayıcı dokümantasyonuna göre üretilir; canlı API'lerle otomatik test edilmez.
