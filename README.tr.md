<h1 align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="docs/assets/logo-dark.svg">
    <img src="docs/assets/logo-light.svg" alt="ltspice-llm" height="72">
  </picture>
</h1>

<p align="center"><b>Türkçe</b> · <a href="README.md">English</a></p>

<p align="center"><b>Dil modeliniz LTspice'ı çalıştırsın.</b></p>

[LTspice](https://www.analog.com/en/resources/design-tools-and-calculators/ltspice-simulator.html), Analog Devices'ın
ücretsiz devre simülatörüdür; grafik arayüz için tasarlanmıştır ve `.log`/`.raw` çıktıları bir dil modelinin
okuyamayacağı kadar büyük ve hamdır. **ltspice-llm** onu arka planda çalıştırır; `.meas` ölçümlerini, çalışma noktasını
ve hataları okur, her dalga formunu kısa bir JSON özete çevirir (min, max, ortalama, RMS ve 15 noktalı trend). Hazır
araç şemalarıyla bir model devre kurar, simüle eder, sayıları okur ve değerleri değiştirir; kütüphane hiçbir model
sağlayıcısına kendisi bağlanmaz.

```text
LLM ya da Python ──(devre)──► ltspice-llm ──► LTspice (arka planda)
        ▲                                         │
        └──────── kısa özet (JSON) ◄──────────────┘
```

## Neler yapabilirsiniz?

- **Netlisti simüle edip sayıları alın.** LTspice arayüzsüz çalışır; `.meas` sonuçları, çalışma noktası ve hatalar
  Python sözlüğü olarak döner. LTspice'ın hata vermeden yazıldığından farklı okuduğu değerler için uyarı da gelir:
  dirençte `1M` (mega değil mili), `4Farads` (femto), UTF-8 yüzünden bozulmuş µ (`Âµ`, şemada da) ve tek pine bağlı
  düğüm. [examples/01_basic_simulation.py](examples/01_basic_simulation.py)
- **Dalga formu çizin.** `.tran` izlerini PNG olarak kaydedin; çizim araçları görüntüyü çok modlu modeller için Base64
  olarak da döndürebilir. [examples/02_waveform_plotting.py](examples/02_waveform_plotting.py)
- **LTspice'ı modele araç olarak verin.** OpenAI, Anthropic, Gemini ya da genel biçimde 10 araç şeması (resmî SDK'ların
  tür tanımlarıyla çevrimdışı sınanır);
  `handle_tool_call` modelin araç çağrılarını çalıştırır. [examples/03_llm_function_calling_demo.py](examples/03_llm_function_calling_demo.py)
- **Araç döngüsünü yazmadan çalıştırın.** `AutonomousCircuitAgent` model fonksiyonunuzu çağırır, istediği araçları
  çalıştırır ve model araç çağırmayı bırakınca durur. Örnekte model bir betikle taklit edilir, API anahtarı gerekmez.
  [examples/08_agent_loop_with_scripted_llm.py](examples/08_agent_loop_with_scripted_llm.py)
- **Bir değeri hedefe göre ayarlayın.** Tek parametrede ikili arama; `.meas` sonucu hedefe tolerans içinde yaklaşana
  kadar. [examples/04_closed_loop_tuning.py](examples/04_closed_loop_tuning.py)
- **Bir filtre tasarımını araçlarla izleyin.** 10 kHz Sallen-Key alçak geçiren: AC analizi ve −3 dB noktası, Bode
  grafiği, basamak yanıtı. Araç çağrıları betikte sabittir.
  [examples/05_filter_design_walkthrough.py](examples/05_filter_design_walkthrough.py)
- **Standart değere yuvarlayın, sıcaklık taraması yapın, hatayı teşhis edin.** E24 yuvarlama, her ölçüm için
  min/max/ortalama/std veren `.step temp` taraması ve bilerek bozulmuş bir devrenin teşhisi.
  [examples/07_quantization_sweep_and_diagnosis.py](examples/07_quantization_sweep_and_diagnosis.py)
- **Tarama ve paralel koşum.** `run_sweep` parametre taramasını tek bir LTspice `.step` koşumunda yapar; `run_batch`
  bağımsız devreleri aynı anda koşar ve örnekler kilitlenmesin diye çözücü iş parçacıklarını sınırlar.
  [examples/10_performance_fast_paths.py](examples/10_performance_fast_paths.py)
- **LTspice koşumlarını tarayıcıda canlı izleyin.** `LTSPICE_LLM_EVENTS=1` iken `python -m ltspice_llm.monitor` yerel
  bir sayfa açar. Sayfada çalışan devreler (aşama, iş parçacığı, büyüyen `.raw`), çekirdek bütçesi ve biten koşumlar
  (LTspice logundan okunan iş parçacığı sayısı ve method) görünür.
  [docs/KILAVUZ.md](docs/KILAVUZ.md#koşumları-tarayıcıda-canlı-izleme)
- **Şemalarınızı tarayıcıda görün.** `python -m ltspice_llm.monitor --asc <klasör>` her `.asc`'yi LTspice
  kütüphanesindeki sembollerle çizer. LTspice'ta ya da koddan kaydedildikten sonraki bir saniye içinde yeniden çizer.
  [docs/KILAVUZ.md](docs/KILAVUZ.md#şemaları-canlı-görüntüleme)
- **Bir formülü LTspice ile sınayıp rapor yazın.** Dalga formları, ölçüm tabloları ve güvenilirlik denetimleriyle tek
  dosyalık HTML rapor. [examples/15_hotplug_damping_validation.py](examples/15_hotplug_damping_validation.py)
- **İki koşumu karşılaştırın, dalga formlarını dışa aktarın.** `compare_circuits` simüle edilmiş iki devre arasında
  hangi netlist değişkenlerinin değiştiğini ve `.meas` sonuçlarının önce/sonra farkını verir; `export_waveforms_csv`
  `.raw` izlerini Excel, MATLAB ya da pandas için CSV'ye yazar. İkisi de genişletilmiş araç kümesindedir
  (`include_extended=True`). [docs/KILAVUZ.md](docs/KILAVUZ.md)
- **Geri besleme döngüsünün faz ve kazanç payını bulun.** Döngüyü bir AC kaynağıyla açıp (Middlebrook enjeksiyonu)
  `.ac` koşun; `raw_loop_margins` her adım için kazanç geçişini, faz payını ve kazanç payını verir, bütün geçişleri
  listeler. `analyze_loop_stability` aracı aynısını model için yapar (genişletilmiş küme). Payları kapalı biçimde
  bilinen üç kutuplu bir döngünün LTspice koşumuna karşı sınandı. Örnek, kapasitif yükün op-amp izleyicinin faz payını
  ne kadar düşürdüğünü ve yalıtım direncinin onu nasıl geri kazandırdığını ölçer.
  [examples/22_loop_stability_capacitive_load.py](examples/22_loop_stability_capacitive_load.py),
  [docs/KILAVUZ.md](docs/KILAVUZ.md)
- **LTspice 26.2'nin otomatik FRA'sını (`.fra`) okuyun, anahtarlamalı dönüştürücülerde de.** Her FRA cihazının kazanç
  geçişi, faz payı ve kazanç payı sonucun `fra` alanında gelir; ölçülmeyen payın nedeni ve cihazın hataları da
  (LTspice'ın çıkış kodu 0 verdiği cihazsız koşum başarısız sayılır). `fra_margins` payları Bode dosyasından tam
  çözünürlükle yeniden hesaplar, `analyze_loop_stability` düğüm vermeden okur. LTspice 26.2.1 loglarıyla sınandı: üç
  kutuplu döngü kapalı biçimle, ADI'nin LTC3306A örneği LTspice'ın kendi değerleriyle örtüşür.
  Örnek, anahtarlamalı dönüştürücünün sonraki koşumlarını `loadstate`'in ne kadar kısalttığını da ölçer.
  [examples/24_fra_loop_gain.py](examples/24_fra_loop_gain.py), [tests/test_fra.py](tests/test_fra.py)
- **Sonuçları spec'lerle doğrulayın.** Sınırları yazın, kararı kod versin: `verify_specs` simüle edilmiş bir
  devrenin `.meas` sonuçlarını `min`/`max` sınırlarıyla karşılaştırır ve her ölçüm için en yakın sınıra payıyla
  birlikte PASS, FAIL ya da UNVERIFIED döner. Steplenmiş koşumda her adım sınanır; LTspice'ın hesaplayamadığı
  ölçüm geçmiş sayılmaz. Her sınır bir belirsizlik (JCGM 106'ya göre koruma bandı) ve kaynak taşıyabilir;
  `numerical_check` devreyi daha sıkı çözücü ayarlarıyla yeniden koşup farkı koruma bandına ekler. Steplenmiş köşe
  koşumunda en kötü adımın `.step` değerleri döner; `model_specs` önce modeli datasheet'ine karşı sınar, model
  geçmezse tasarımın PASS'ı UNVERIFIED olur. [docs/KILAVUZ.md](docs/KILAVUZ.md)
- **Tezgâh ölçümünü simülasyonla karşılaştırın.** `compare_bench` donanımdaki okumaları (CSV ya da JSONL) okur, her
  birini aynı adlı `.meas` sonucunun yanına koyar ve belirtilen belirsizlikler içinde uyuşup uyuşmadıklarına karar
  verir; belirsizliği olmayan okumaya karar verilmez. `bench_study` rapora "Donanımda ölçülenler" bölümünü ekler.
  [docs/KILAVUZ.md](docs/KILAVUZ.md#tezgâh-ölçümünü-simülasyonla-karşılaştırma)
- **İz uzunluklarını KiCad kartından okuyun.** `read_kicad_board` bir `.kicad_pcb` dosyasını KiCad olmadan okur, iki
  pad arasındaki en kısa iz yolunu bulur ve netlist için R/L/C modeline çevirir; dielektrik ve bakır kalınlığı kartın
  katman yapısından alınır. `read_board_trace` aracı aynı işi modele yaptırır. Okuyucu kart dosyasını yalnızca okur
  ve KiCad'in kendi hesabıyla karşılaştırıldı. Uçtan uca örnek yolu bir besleme devresine ekler, LTspice'ta DC
  düşümünü ve yük basamağındaki çökmeyi ölçer.
  [examples/21_board_trace_to_simulation.py](examples/21_board_trace_to_simulation.py),
  [docs/KILAVUZ.md](docs/KILAVUZ.md)
- **Sonuçları sunuma ve hareketli GIF'e dökün.** İki ajan skill'i simülasyon sonuçlarından düzenlenebilir bir `.pptx`
  sunum ve döngülü dalga formu GIF'leri üretir; uçtan uca örnek LTspice'ı koşar, raporu, iki GIF'i ve sunumu üretir.
  [examples/19_simulation_to_slides.py](examples/19_simulation_to_slides.py),
  [ajan skill'leri](#ajan-skillleri-sunum-ve-hareketli-gif)

Ayrıca: `.asc` şemalarını okuma, değiştirme, üretme ve bağlantısız pinleri bulma (bkz. [docs/KILAVUZ.md](docs/KILAVUZ.md)).

## ltspice-llm mi, LTspice'ın kendi MCP sunucusu mu?

LTspice 26.1.0'dan (Ağustos 2026) beri kendi MCP sunucusuyla geliyor: `ltspice-mcp-bridge.exe`. Claude Code, Claude
Desktop, Cursor ya da GitHub Copilot gibi bir yapay zekâ asistanını LTspice'ta açık olan şemaya bağlar: asistan şemayı
okur ve düzenler, simülasyonu koşar ve sonuçları siz izlerken okur; Windows'ta LTspice bu araçları sizin için ayarlayabilir
(*Tools > Configure Third-Party AI Assistants*; LTspice yardımı, "Third Party AI Tools"). Ekrandaki tasarım hakkında bir
asistanla konuşmak istiyorsanız onu kullanın.

ltspice-llm, LTspice'ı pencere açmadan bir programın sürdüğü işler içindir:

- Python betikleri ve CI işleri: çözücü iş parçacıklarını sınırlayarak örneklerin kilitlenmediği parametre taramaları
  ve paralel koşumlar, hedefe göre değer ayarı, E serisine yuvarlama, yakınsama teşhisi ve HTML raporları.
- Bir model API'si (Anthropic, OpenAI, Gemini ya da yerel bir model) üzerinde kendi ajanınız; ham `.log` ve `.raw`
  dosyaları yerine her koşumun kısa JSON özeti.

## Hızlı başlangıç

Gerekenler: Windows, Python 3.10 ya da üstü ve ayrıca kurulmuş bir LTspice
([Analog Devices'tan indirin](https://www.analog.com/en/resources/design-tools-and-calculators/ltspice-simulator.html)).

```bash
pip install ltspice-llm
```

Örnekler, ajan skill'leri ve testler pakette değil, depodadır. Onları kullanmak için depoyu klonlayıp kurun:

```bash
git clone https://github.com/antares-io-C/ltspice-llm.git
cd ltspice-llm
pip install -e .
```

Bir RC alçak geçiren filtreyi simüle edip ölçümlerini okuyun:

```python
from ltspice_llm import LTSpiceAdapter

netlist = """* RC Alcak Geciren Filtre
V1 in 0 PULSE(0 5 0 1n 1n 1m 2m)
R1 in out 1k
C1 out 0 1u
.tran 5m
.meas tran v_max MAX V(out)
.meas tran v_tau FIND V(out) WHEN time=1m
.end
"""

result = LTSpiceAdapter().run_netlist(netlist, circuit_name="rc_filter")
print(result.success)        # True
print(result.measurements)   # {'v_max': 3.64623451233, 'v_tau': 3.16060549511, 'v_tau_at': 0.001}
print(result.to_llm_dict())  # dil modeline verilecek kısa özet
```

`v_tau`, basamaktan bir zaman sabiti (RC = 1 ms) sonraki çıkıştır: 5 V × (1 − 1/e) ≈ 3,16 V.

Bir modelin araçları nasıl kullandığını görmek için ajan döngüsünü betikli bir modelle çalıştırın (API anahtarı
gerekmez):

```bash
python examples/08_agent_loop_with_scripted_llm.py
```

LTspice bilinen kurulum konumlarında kendiliğinden bulunur; başka bir yerdeyse yolunu `LTSPICE_EXE` ortam değişkenine
yazın.

### Kendi şemanız ya da netlistiniz

```python
result = LTSpiceAdapter().run_netlist(r"C:\tasarimlar\buck\buck.asc", circuit_name="buck")
```

Dosya yoluyla verilen devre, LTspice arayüzündeki gibi kendi klasöründe koşulur: yanındaki model dosyaları (göreli
`.include` ve `.lib`) ve kendi sembolleriniz bulunur. Koşum sırasında klasörde `_ltspice_llm_*`
adlı geçici bir kopya durur; koşum bitince kopya ve sonuçlar adaptörün çalışma alanına taşınır, dosyanız değişmez.

## Yapay zekâ ile kullanım

```python
from ltspice_llm import get_ltspice_tool_schemas, handle_tool_call

tools = get_ltspice_tool_schemas("anthropic")   # "openai" | "anthropic" | "gemini" | "generic"

# Modele tools'u verin. Model bir araç çağırdığında adını ve argümanlarını iletin:
result = handle_tool_call("create_or_replace_circuit",
                          {"circuit_name": "rc_filter", "netlist_code": netlist})
# result bir sözlüktür; JSON'a çevirip modele araç sonucu olarak geri verin.
```

Döngüyü kendiniz yazmak istemezseniz `AutonomousCircuitAgent` modelinizi çağırır, istediği araçları çalıştırır ve
model bitene kadar devam eder. Hiçbir sağlayıcıya kendisi bağlanmaz, API anahtarı okumaz; modeli siz bir fonksiyon
olarak verirsiniz. Claude ile eksiksiz bir döngü (`pip install anthropic`, ardından `ANTHROPIC_API_KEY`):

```python
import anthropic

from ltspice_llm import AutonomousCircuitAgent, get_ltspice_tool_schemas
from ltspice_llm.providers import from_anthropic, to_anthropic

client = anthropic.Anthropic()
tools = get_ltspice_tool_schemas("anthropic")  # bir kez kurulur: araç listesi konuşma boyunca değişmemeli


def llm(history, _tools):
    system, messages = to_anthropic(history)
    response = client.beta.messages.create(
        model="claude-opus-5-5",
        max_tokens=16000,
        output_config={"effort": "high"},
        betas=["server-side-fallback-2026-07-01"],
        fallbacks="default",  # Claude isteği reddederse API onu başka bir Claude modelinde yeniden dener
        system=system,
        tools=tools,
        messages=messages,
    )
    if response.stop_reason == "refusal":
        raise RuntimeError(f"Claude isteği reddetti: {response.stop_details}")
    return from_anthropic(response)


agent = AutonomousCircuitAgent()
outcome = agent.run("1 kHz kesim frekanslı bir RC alçak geçiren filtre tasarla ve -3 dB noktasını LTspice'ta doğrula.",
                    llm)
print(outcome["final_message"])
```

`from_anthropic` Claude'un düşünme bloklarını saklar, `to_anthropic` önceki her turu değiştirmeden geri gönderir: güncel
Claude modelleri düşünmeyi konuşmaya bağlar; düzenlenmiş bir geçmişte bu düşünme kaybolur ya da istek reddedilir. Aynı
modülde OpenAI (`to_openai`, `from_openai`) ve Gemini (`to_gemini`, `from_gemini`) dönüştürücüleri de var. Döngüyü API
anahtarı olmadan denemek için modeli betikten oynatan
[examples/08_agent_loop_with_scripted_llm.py](examples/08_agent_loop_with_scripted_llm.py)'yi çalıştırın.

Araç açıklamaları, araç sonuçlarındaki mesajlar ve ajanın varsayılan sistem istemi Türkçedir.
`system_prompt=CIRCUIT_DESIGNER_SYSTEM_PROMPT_EN` ajana bu istemin İngilizce çevirisini verir.

## Örnekler

Çalıştırılabilir 15 örneğin hepsi [examples/](examples/) klasöründe. Etkileşimli bir terminal arayüzü de var:
`python interactive_designer.py`.

## Ajan skill'leri: sunum ve hareketli GIF

İki [Agent Skills](https://agentskills.io/specification) skill'i simülasyon sonucunu başkalarına gösterilecek
malzemeye çevirir. Betikleri `ltspice_llm`'i içe aktarmaz; `pip install -e ".[media]"` (python-pptx, Pillow) ister.

- [narrative-pptx](.agents/skills/narrative-pptx/SKILL.md): JSON hikâye şemasından düzenlenebilir `.pptx` (iddia
  cümlesi başlıklar, yedi düzen, açıklamalı grafikler, konuşmacı notları) ve geometri/görsel denetim.
  `python .agents/skills/narrative-pptx/scripts/deck_builder.py .agents/skills/narrative-pptx/assets/example_spec.json -o sunum.pptx`
  örnek sunumu derler.
- [explainer-gif](.agents/skills/explainer-gif/SKILL.md): dalga formundan ya da parametre taramasından, slaytta
  okunabilir kalan döngülü GIF (poster kare, kenarlarda ağır çekim, kalıcı balonlar, en az okuma süresi) ve doğrulayıcı.

[examples/19_simulation_to_slides.py](examples/19_simulation_to_slides.py) LTspice'ı koşturup raporu, iki GIF'i ve
sunumu uçtan uca üretir. Üçüncü skill [verify-review](.agents/skills/verify-review/SKILL.md), bir yapay zekâ
incelemesinin iddialarını uygulamadan önce LTspice ölçümüyle doğrular.

Skill'ler `.agents/skills/` altında; Antigravity ve diğer Agent Skills istemcileri orada bulur. Claude Code yalnızca
`.claude/skills/`'i okur; orada her skill için aynı ad ve açıklamayı taşıyan kısa bir yönlendirme dosyası var,
`tests/test_skills.py` ikisinin eşleştiğini denetler.

## Proje yapısı

```text
ltspice_llm/      kütüphane: LTspice adaptörü, çıktı ayrıştırıcıları, LLM araçları, teşhis, rapor
examples/         çalıştırılabilir örnekler
docs/             ayrıntılı kullanım kılavuzu ve ölçümle doğrulanmış dersler
tests/            testler (çoğu LTspice olmadan koşar)
scripts/          kalite kapısı ve test araçları
.agents/skills/   ajan skill'leri: sunum ve hareketli GIF
```

## Testler

```bash
pip install -e ".[dev]"
python scripts/check.py          # lint + LTspice gerektirmeyen testler
python scripts/check.py --full   # testler ve örnekler gerçek LTspice ile
```

## Sınırlamalar

- Simülasyonlar yalnızca Windows'ta, LTspice 26.1.1 ve 26.2.1 ile koşuldu. Kod macOS'ta da LTspice'ı arar ve Linux'ta
  `LTSPICE_EXE` ile bir Wine sarmalayıcısını kabul eder, ama ikisi de denenmedi. CI yalnızca LTspice gerektirmeyen
  testleri koşar (Ubuntu ve Windows; Python 3.10, 3.12 ve 3.14).
- Araç katmanı (`handle_tool_call`, `AutonomousCircuitAgent`) dil modelinin netlistinde dosya yazan direktifleri
  (`.wave`, `.savebias`, `savestate`) ve çalışma alanı dışını okuyan yolları (mutlak yol, `..`, `%USERPROFILE%` gibi
  ortam değişkenleri) reddeder; kütüphane adları (`.lib standard.dio`) serbesttir. Girdi güvenilirse
  `allow_file_access=True`. Doğrudan `LTSpiceAdapter.run_netlist` çağıran kod denetlenmez. Modelin netlistleri
  adaptörün çalışma alanında koşar (varsayılan: geçici klasörde `ltspice_llm_runs`); modelin bir üretici model dosyasını
  kullanabilmesi için dosyayı bir klasöre koyup `handle_tool_call`'a ya da `AutonomousCircuitAgent`'a
  `adapter=LTSpiceAdapter(workspace_dir=o_klasor)` verin.
- Sağlayıcı şema biçimleri belgelerine göre üretilir; canlı API'lerle otomatik test edilmez.

## Daha fazlası

- [docs/KILAVUZ.md](docs/KILAVUZ.md): tüm özellikler, API ayrıntıları, performans ölçümleri, kilitlenme koruması ve
  bilinen sınırlamaların tamamı (İngilizce: [docs/GUIDE.md](docs/GUIDE.md))
- [docs/](docs/): LTspice ve performans üzerine ölçümle doğrulanmış dersler
- [CHANGELOG.md](CHANGELOG.md): sürüm geçmişi
- [CONTRIBUTING.md](CONTRIBUTING.md): katkı ve kalite kapısı

## Lisans

1.9.0'dan beri AGPL-3.0-or-later; metni [LICENSE](LICENSE) dosyasında. 1.8.0'a kadarki sürümler GPL-3.0-or-later ile
yayımlandı ve öyle kalır. Değiştirilmiş bir sürümü ağ üzerinden hizmet olarak sunan, AGPL gereği kaynak kodunu o
hizmetin kullanıcılarına sunmak zorundadır. Telif hakkı © 2026 ltspice-llm contributors.

LTspice, Analog Devices, Inc.'in tescilli markasıdır. Bu proje Analog Devices ile bağlantılı değildir ve onun
tarafından desteklenmez. LTspice'ı ayrıca kurmanız gerekir; bu depo LTspice'ı dağıtmaz.
