# Değişiklik Günlüğü

## 1.9.1 — 2026-12-13

PyPI'daki ilk sürüm: `pip install ltspice-llm`. Kütüphanenin kodu 1.9.0 ile aynı.

- `.github/workflows/release.yml` yayımlar: `v*` etiketi PyPI'a, elle başlatma TestPyPI'a. Trusted Publishing
  kullanılır, depoda parola ya da API anahtarı yoktur; yayımlama yetkisi yalnız yayımlama işlerindedir.
- README.md'nin bağlantıları mutlak: PyPI sayfası README'den üretilir ve göreli bağlantıyı çözmez (1.9.0'ın
  README'sinde logo dahil 36 hedef kırık kalıyordu). Yeni testler hedeflerin ve çapaların var olduğunu denetler.

## 1.9.0 — 2026-12-13

Lisans (1.9.0'dan itibaren): GPL-3.0-or-later yerine AGPL-3.0-or-later. AGPL, GPL'ye tek bir madde ekler (§13):
değiştirilmiş bir sürümü ağ üzerinden kullananlara kaynak kodu sunulmalı. 1.8.0'a kadarki sürümler GPL-3.0-or-later
olarak kalır.

Düzeltildi (2026-12-08):

- Bildirilmemiş bağımlılıklar: `docs/references/fetch_references.py` `pymupdf`'yi, `scripts/flows.py` `coverage`'ı içe
  aktarıyordu ama ikisi de pyproject'te yoktu; depoyu yeni bir makinede kuran ModuleNotFoundError alıyordu. Yeni `refs`
  eki (`pip install -e ".[refs]"`, `pymupdf>=1.24.3`); `coverage` artık `dev`'de. Belge betiği `pymupdf` yokken indirmeye
  başlamadan durur ve kurulacak eki söyler: eskiden PDF'yi indirip metne çevirirken çöküyor, inen veri yazılmıyordu.
  Yeni test paket dışındaki bütün betiklerin (örnekler, kapı betikleri, skill'ler, hook'lar, testler, docs) importlarını
  bildirilen bağımlılıklarla karşılaştırır; pip'ten kurulamayan tek muafiyet KiCad'in Python'unda koşan
  `examples/kicad_oracle.py` (`pcbnew`, `wx`).
- `.asc` bütünlüğü (kalite kapısı ve Stop hook'u) UTF-8 ile yazılmış Yunanca μ'yü (U+03BC, CE BC) yakalamıyordu. LTspice
  onu `Î¼` okur ve değer milyon kat büyük çıkar (ADI TROUBLESHOOTING-GUIDE "Mis-Encoded Micro Sign", 2026-11-28).
  Örnek 12 bunu LTspice 26.2.1'de ölçer: UTF-8'de τ ölçülemez (C = 1 F), `encode_asc_text`'in yazdığı UTF-16LE'deki
  `1μ` ise 1 µF okunur. Denetim artık CE BC'yi ve UTF-16 dosyadaki `Î¼`'yü de bildirir.

Düzeltildi (2026-12-09):

- `.asc` bütünlüğü BOM'lu UTF-16 şemayı temiz sayıyordu. LTspice 26.2.1'in netlisteri onu "Unknown schematic syntax"
  diye reddeder (örnek 12 yeni kontrolü); `run_netlist` BOM'u atıp okuduğu için sorun görünmüyordu. Artık bildirilir.
- LTspice'ın MCP köprüsü (`ltspice-mcp-bridge.exe`) ilk araç çağrısında penceresiz bir `LTspice.exe -mcpserver` açar ve
  oturum boyunca tutar. Hook'lar onu batch koşum sayıyor, MCP'li oturumda LTspice'lı pytest'i engelliyor ve Stop
  kapısının testlerini atlatıyordu. `-mcpserver` süreci artık batch sayılmaz (gerçek köprüyle doğrulandı).
- Örnek 20 KiCad'in Python'unu yalnız `Program Files` altında arıyordu; winget KiCad 10'u kullanıcı başına
  (`%LOCALAPPDATA%\Programs\KiCad`) kurar ve KiCad tanık testi kurulumdan sonra da atlanıyordu. İki konum da aranır.

Yeni (2026-12-09):

- `python examples/10_performance_fast_paths.py --scaling`: 12 bağımsız devrede `run_batch` hızlanmasını eşzamanlı
  örnek sayısına göre ölçer. Ryzen 5 5600X'te 4 örnek 3,06x, 12 örnek 6,19x (hibrit i7-1255U'da en iyisi 4 örnekti);
  belgelerdeki paralellik sayılarının kaynağı.
- Belgeler ve depo açıklaması LTspice 26.2.1'i de gösterir (tam paket ve örnek 12 bu sürümde geçti).
- LTspice 26.2'nin otomatik FRA'sı (`.fra`): `SimulationResult.fra` her FRA cihazının kazanç geçişini, faz ve kazanç
  payını, ölçülmeyen payın nedenini, cihazın hatalarını ve Bode dosyasını (`bode_raw`) verir (`parse_fra_results`;
  Bode satırı, `nobode` tarama satırı ve steplenmiş koşumun PhaseMargin/GainMargin tablosu). `fra_margins` payları
  Bode dosyasından hesaplar (LTspice'ın `gain_1` izi -T'dir); `analyze_loop_stability` `.fra` koşumunda düğüm
  istemez. Sonucu olmayan cihaz uyarıya girer. Kayıtlar `examples/14 fra` (LTspice 26.2.1, ADI'nin LTC3306A örneği
  dahil); üç kutuplu döngüde LTspice'ın payları elle hesapla 4 basamakta örtüşür.

- `compare_bench` / `bench_study` (`ltspice_llm.bench`): tezgâh (donanım) okumalarını aynı adlı `.meas` sonucuyla ve
  spec'lerle karşılaştırır, rapora "Donanımda ölçülenler" bölümünü ekler. Kurallar `check_specs`'inkiler:
  belirsizlikler doğrusal toplanır, belirsizliksiz okumaya karar verilmez. CSV (`;` ve ondalık virgül dahil) ve
  JSONL okunur; tezgâh değerinde SPICE çarpanı okunmaz.
- `examples/24_fra_loop_gain.py`: aynı döngüde `.fra`, `.ac` Middlebrook ve elle hesap; ADI'nin LTC3306A örneğinde
  `.fra savestate` / `loadstate` (sonraki koşumun süresi ve payı). GUIDE/KILAVUZ'da "Otomatik FRA" bölümü.
- AC özeti fazı da verir: `phase_min_deg`, `phase_max_deg` ve genlik önizlemesiyle aynı noktalarda
  `sampled_phase_preview_deg`, LTspice'ın gösterdiği gibi (-180°, 180°]. Eskiden yalnız genlik vardı.
- `number_tail_warnings` ve `run_netlist` uyarısı: değeri yazıldığından farklı okunan direnç `1M` (mili),
  kondansatör `4Farads`/`1F` (femto) ve bozuk kodlanmış `Âµ`/`Î¼` (bobinde de; ADI "Engineering Multipliers",
  "Mis-Encoded Micro Sign"). Gömülü ondalık uyarıdaki değere LTspice'ın okuduğu gibi yansır: örnek 12 ölçümünde
  `4M7` = 4.7m, ama `1.5M7` = 2.2m (rakamlar sayıya eklenir) ve `.1M5` = 0.1m. LTspice bunlarda hata vermez.
  UTF-8 kaydedilmiş bir `.asc` koşulunca da uyarı gelir (LTspice şemayı cp1252 okur, `4.7µ` 4.7 olur). Örnek 12
  `.options reject_number_tails`'i ölçer: `100pF`, `5V` ve `1Âµ` hata, `1µ` ve `100p` geçer.
- Araç şemaları resmî SDK'ların tür tanımlarıyla çevrimdışı sınanır (`anthropic`, `openai`, `google-genai`,
  `jsonschema`; `dev` ekinde).
- `.github/workflows/release.yml`: `v*` etiketinde paketi kurar, `twine check --strict` ile denetler, wheel'i temiz
  ortamda içe aktarır ve artefakt olarak saklar; PyPI'a yayımlamaz. Issue ve PR şablonları.
- GUIDE/KILAVUZ CI'ın neden LTspice koşmadığını LTspice lisansından (§1, §4, §5) açıklar.

Düzeltildi (2026-12-09, `.fra`):

- FRA cihazı olmayan `.fra` netlisti başarılı görünüyordu: LTspice analiz yapmaz, çıkış kodu 0 döner ve logdaki
  ".FRA requires at least one enabled fra device." satırında `Error:` öneki yoktur. Artık hata.
- `.fra` analiz komutu sayılmıyordu: `.raw` üretilmeyen `.fra` koşumu hatasız kalabilirdi. LTspice `.fra`'yı başka
  bir analizle birlikte "More than one analysis specified." diye reddeder; sistem istemi de bunu söyler.
- MHz'teki geçiş okunmuyordu: LTspice birimi kısaltmadan yazar ("F(0dB) = 1.233 Megahertz"), pay `None` kalıyordu.
  Ayrıştırıcı artık yalnız LTspice'ın yazdığı birimleri (Hz, kHz, Megahertz) okur; başkası `problems`'a düşer.
- MCP hook düzeltmesi yolunda "-mcpserver" geçen bir `-b` koşumunu da batch dışı sayıyordu; artık argüman eşleşir.
- Derleyici biçimli FRA hatası ("<netlist>(4): FRA Instance @1 has a grounded terminal ...") hem hatalara hem
  uyarılara giriyordu; artık yalnız hata.

## 1.8.0 — 2026-11-20

Yeni (2026-11-19):

- Canlı LTspice monitörü (`python -m ltspice_llm.monitor`, `ltspice_llm.events`): `LTSPICE_LLM_EVENTS=1` iken her
  `run_netlist` (`run_sweep`/`run_batch` içindekiler de) durum geçişlerini süreç başına bir JSON Lines dosyasına yazar.
  Yerel sayfada (127.0.0.1:8765) çalışan devreler (aşama, iş parçacığı, büyüyen `.raw`, son değişim), çekirdek bütçesi
  ve biten koşumlar (logdan `Maximum thread count` ve `method`, ilk hata, tıklanınca log) görünür. Ölen sürecin
  koşumu "yarım kaldı" olur. Olaylar varsayılan kapalı; yazma hatası sonucu değiştirmez. 7 günlük saklama süresi yalnız
  olay dosyalarına (`<pid>-<ms>.jsonl`) uygulanır: `LTSPICE_LLM_EVENT_DIR` kullanıcının kendi `.jsonl` verisinin durduğu
  bir klasörse o dosyalar silinmez. i7-1255U'da açıkken olay başına 0,5 ms (makine yüklüyken 1,2 ms), kapalıyken 0,4 µs
  (examples/23). Olay dosyasına komut satırından yalnız betiğin yolu yazılır: argümanlar gizli bilgi taşıyabilir. Olay
  dosyası dış girdi sayılır: bozuk satır (sonlu sayı olmayan ya da uç zaman, `NaN`/`Infinity`/taşan sayı, liste olmayan
  `argv`, NUL içeren, UTF-16'da 32767 birimi aşan, adı boş ya da Linux'ta kodlanamayan yol, metin olmayan `source`,
  imkânsız PID ya da kira) yalnız kendisi düşer, sayfayı bozmaz. Sunucu yanıtı ASCII kaçışlı JSON'dur: Linux'ta UTF-8
  olmayan dosya adı da sayfayı bozmaz. Sayfanın bağlantıya koyamayacağı (eşleşmemiş vekilli) yol gönderilmez ve
  listelenmez; sayfa betiği bir satırı çizemese de yoklamayı sürdürür. Kendi yazarımız sonlu olmayan ayarı (ör.
  `stall_timeout=float("inf")`) null yazar. Deponun
  ortak `.claude/settings.json`'ı olayları kütüphane gibi kapalı bırakır; Claude Code'un koşumlarını görmek isteyen
  `LTSPICE_LLM_EVENTS=1`'i kendi `.claude/settings.local.json`'ına (git'e girmez) yazar. Testler olayları kapatır.
  SECURITY.md monitörün neye karşı korunduğunu (web sayfaları: `Host`, `Origin`, CSP) ve neyin kapsam dışı olduğunu
  (aynı bilgisayardaki diğer kullanıcılar) yazar.
- Şema görüntüleme (`ltspice_llm.asc_view`, monitörün `/sema` sayfası): `.asc` şeması semboller `.asy`
  kütüphanesinden okunarak SVG'ye çizilir. Bu çizim kabloları, toprak ve ağ etiketlerini, öznitelikleri, pin adlarını,
  yorum ve komutları ve kavşak noktalarını içerir. `python -m ltspice_llm.monitor --asc <klasör>` izlenen klasördeki,
  LTspice'ta son açılan ve koşulan şemaları listeler; kaydedilen şemayı bir saniye içinde yeniden çizer. `--asc`
  verilmezse çalışma klasörü ve LTspice'ın çalışma klasörü izlenir (`reference.ltspice_working_dir`,
  `ltspice_recent_files`). Sayfadaki "Ekle" kutusu monitörü yeniden başlatmadan klasör ya da `.asc` ekler, × bırakır;
  eklenenler `%APPDATA%\ltspice_llm\monitor.json`'da saklanır. Bu POST isteğini yalnız monitörün kendi sayfası
  gönderebilir: `Origin` ve `X-LTspice-Monitor` başlığı denetlenir. LTspice 26.1.1'in 4334 örnek
  şeması hatasız ve eksik sembolsüz çiziliyor (medyan 17 ms). Kavşak kuralı (ortasından geçilen kablo iki sayılır)
  LTspice 26.1.1'in netlisteriyle ölçüldü: bölünmemiş T ve eğik kablonun ortasına inen uç bağlanır, ucu olmayan
  kesişme bağlanmaz (examples/23).

Düzeltildi (2026-11-19):

- Süreler tek saatle (2026-11-20): LTspice'ın süresi, zaman aşımı/takılma bekçisi ve çekirdek beklemesi koşumun
  `elapsed_seconds`'ıyla aynı saatle (`time.perf_counter`) ölçülür. Windows'ta Python 3.13'ten önce `time.monotonic`
  15,6 ms adımlıdır (GetTickCount64); CI'ın Windows/Python 3.12 işinde LTspice'ın süresi koşumunkinden uzun çıktı
  (0,313 > 0,303).
- Monitör: aynı saat adımında biten koşumlar en yeni önce listelenir (Windows'ta Python 3.13 öncesi `time.time()` 15,6 ms
  adımla ilerler, iki koşum aynı zamanı alabilir; eşitlikte bitiş olaylarının okuma sırası belirler). Linux'ta büyük harfli `.ASC`
  listeleniyor ama çizilmiyordu (çizim izni harfe duyarlıydı, tarama değil).
- `scripts/mutants.py`: 1.7.0'daki `compare` düzeltmesi büyük/küçük harf katlamasını `_fold_token`'a taşıyınca iki
  mutantın değiştireceği metin koddan kalkmıştı; haftalık iş 2026-11-16'da bu yüzden kırmızıydı (614/616, `ESKİ`).
  İkisi aynı anlamla yeni metne taşındı. Monitörün sonradan değişen iki satırı ve `ltspice_working_dir`'in
  `UserCmpDir` aramasıyla aynı satırı taşıması üç mutantı daha eskitiyordu; onlar da taşındı.

## 1.7.0 — 2026-11-14

Yeni (2026-11-13):

- Döngü kararlılığı (`ltspice_llm.stability`): `stability_margins` karmaşık döngü kazancı T(jω) örneklerinden kazanç
  geçişini, faz payını ve kazanç payını verir. Bütün geçişler listelenir; başlık değerleri karamsar seçilir (en küçük
  faz payı, 0 dB'ye en yakın kazanç payı). dB ve faz log f'e göre aradeğerlenir. `raw_loop_margins` aynı hesabı bir
  `.ac` koşumunun `.raw`'ından, Middlebrook enjeksiyonuyla açılmış döngüde (T = -V(y)/V(x)) adım adım yapar.
- `analyze_loop_stability` aracı (genişletilmiş küme; varsayılan 10 araç değişmedi). Steplenmiş koşumda her adımın
  parametre değerleri `.log`'dan `params` olarak döner.
- `verify_specs` aracı ve `check_specs` fonksiyonu (`ltspice_llm.specs`): `.meas` sonuçlarını `min`/`max`
  sınırlarıyla karşılaştırıp ölçüm başına PASS/FAIL/UNVERIFIED ve en yakın sınıra payı verir. Steplenmiş koşumda
  her adım sınanır (ortalama değil); logda olmayan ya da LTspice'ın hesaplayamadığı ölçüm geçmiş sayılmaz.
- `verify_specs` belirsizliği (2026-11-14): `uncertainty` iki yanlı koruma bandıdır (JCGM 106:2012 8.3.2
  korumalı kabul, 8.3.3 korumalı ret; `docs/references` `jcgm-106-2012`), sınıra belirsizlikten yakın sonuç
  `UNVERIFIED`. `source` sınırın kaynağıdır, yoksa uyarı. `numerical_check` devreyi `reltol=1e-4` ve Gear ile
  (sıkıştırma kapalı) yeniden koşup her ölçümün en büyük farkını koruma bandına ekler.
- `verify_specs` köşeleri ve modeli (2026-11-14): steplenmiş koşumda her sonuç en kötü adımın `.step` değerlerini
  `worst_params` olarak verir; yalnız tek koşum sınandıysa (ve hiçbir spec kalmadıysa) köşe uyarısı döner.
  `model_specs` (ve `model_circuit`) modelin kendisini datasheet'ine karşı sınar; geçmezse tasarımın PASS sonuçları
  UNVERIFIED olur (`require_model`).

Düzeltildi (2026-11-13):

- `compare_netlists` / `compare_circuits`: `GND` düğümü `0` sayılır (ADI README "`GND` is a synonym for `0`"); `1µ`
  (ve casefold'un ürettiği Yunanca `μ`) `1u` sayılır, `.param` ve `.options` değerlerinde de. Eskiden ikisi de değişmemiş
  devrede "değişken değişti" diyordu.
- Testlerin beklenen değerleri üç kutuplu döngünün kapalı biçiminden ve Routh-Hurwitz ölçütünden gelir. Araç testi
  LTspice 26.1.1'in kaydettiği gerçek bir `.ac` koşumunu okur (`examples/14` "loop3", `tests/data/ref26_ac_loop3.*`).
- `examples/22_loop_stability_capacitive_load.py`: kapasitif yüklü op-amp izleyicide faz payı (yüksüz → CL → CL +
  Riso, her adımda tek değişken) ve adım yanıtındaki aşma; `SimulationReport` ile rapor. Aynı T(jω) kapalı biçimden de
  hesaplanıp LTspice'ınkiyle karşılaştırılır.

## 1.6.0 — 2026-11-13

Yeni (2026-11-13):

- KiCad kart okuyucu (`ltspice_llm.board`): iz uzunluğu elle girilmez, `.kicad_pcb` dosyasından okunur.
  `read_kicad_board` dosyayı yalnız okur (KiCad 6 ve sonrası; KiCad kurulu olmasa da çalışır),
  `KicadBoard.trace_path` iki pad arasındaki en kısa iz yolunu bulur, `BoardPath.parasitics` her parçayı kartın katman
  yapısındaki dielektrik kalınlığı, bağıl geçirgenlik ve bakır kalınlığıyla `calculate_trace_parasitics`'e verir,
  `inject_board_path_into_netlist` yolu netliste ekler. Bağlantı yalnız bakır dökümden geçiyorsa, yol iç katmandaysa
  (stripline) ya da yönlendirilmemişse `BoardPathError` verilir: uzunluk uydurulmaz. İzin altındaki dönüş düzleminin
  örtme oranı, paralel yol ve döküm uyarı olarak döner. Via'lar sayılır; değerleri girdidir.
- `read_board_trace` aracı (genişletilmiş küme; varsayılan 10 araç değişmedi). Kart yolu çalışma alanında olmalı:
  `allow_file_access` olmadan mutlak yol, `..`, `~`, `%VAR%` ve dışarıyı gösteren bağlantı reddedilir. Yalnız
  `.kicad_pcb` okunur; okunamayan dosyanın içeriği hata iletisine yansıtılmaz.
- Uçtan uca örnek `examples/21_board_trace_to_simulation.py`: karttan okunan yol bir besleme devresine eklenir.
  LTspice'ta DC düşüm I × R ile, yük basamağındaki çökme ideal telle karşılaştırılır; Gear denetimiyle rapor yazılır.
  Kendi kart için `--kart <dosya> --yol <REF.PAD> <REF.PAD>`. LTspice entegrasyon testi: eklenen yolun DC direnci
  elle hesapla aynı.
- Doğrulama: okuyucu KiCad 10.0.3'ün kendi `pcbnew` hesabıyla karşılaştırıldı (`examples/20_kicad_board_checks.py`;
  KiCad tarafı `examples/kicad_oracle.py`). İki sentetik test kartı ve KiCad'in demo kartlarından 13'ünün 12'si aynı
  çıktı: iz uzunlukları, pad konumları, bağlı pad kümeleri, dökümün örttüğü noktalar. Kalan demo bakır katmana çizilmiş
  netli bir şekil içeriyor; okuyucu çizimi bakır saymaz, uyarı verir. Sentetik kartlar ve KiCad tanıkları
  `tests/data/kicad10_*`, testler `tests/test_board.py`, use case `tests/usecases/board_trace.json`; ölçümler ve KiCad'in
  Python'unun tuzakları (kartın yanına proje dosyası yazması, ekranda yanıt bekleyen uyarı pencereleri)
  `docs/LESSONS_LEARNED_KICAD.md`.

## 1.5.0 — 2026-11-11

Yeni (2026-11-11):

- `compare_circuits` aracı ve `compare_netlists` / `compare_measurements`: simüle edilmiş iki devrenin netlist farkı
  (değişen eleman, `.param`, `.options` seçeneği, analiz komutu) ve ortak `.meas` sonuçlarının farkı. Tam olarak bir
  değişken değiştiyse `single_variable` doğrudur; `.meas` tanımı iki devrede farklı olan ölçüm `same_definition: false`
  ile işaretlenir. Steplenmiş koşum karşılaştırılmaz.
- `export_waveforms_csv` aracı ve fonksiyonu: `.raw` izlerini CSV'ye yazar. Değerler yuvarlanmaz, Tstart kayması zamana
  eklenir, `.ac` izleri `re(...)` / `im(...)` sütunlarına, steplenmiş koşum `step` sütunuyla yazılır; sütun ve ondalık
  ayırıcı seçilebilir. `remove_circuit` ve `cleanup_workspace` çalışma alanındaki `.csv` dosyasını da siler.
- İki araç da genişletilmiş kümededir (`include_extended=True`); varsayılan 10 araç değişmedi.
- `docs/GUIDE.md`: `docs/KILAVUZ.md`'nin İngilizce çevirisi; README artık onu gösterir. `tests/test_docs.py` iki
  belgenin başlık, tablo ve kod bloğu yapısının aynı kaldığını denetler. Kılavuzun proje ağacına `providers.py` eklendi.
- Antigravity hook'ları (`.agents/hooks.json`): `.claude/hooks/` altındaki dört hook (oturum başı, komut ve düzenleme
  öncesi, tur sonu) Antigravity'de de çalışır. Betikler girdinin hangi ajandan geldiğini tanır ve o ajanın çıktı
  biçimini yazar; sorun yoksa hiçbir şey basmaz, çünkü Antigravity'de `"allow"` kullanıcının onay adımını atlar.
  İki ajanda da `guard_tests.py` `.asc` dosyasına Edit/Write'ı, `pre_ltspice_guard.py` `git clean` ve
  `git reset --hard`'ı (`git -C` ve `cmd /c` içinde de) reddeder. Tur sonu kapısı Antigravity'de yalnız tur
  kendiliğinden bitince koşar; arka plan görevi sürerken ya da tur başka nedenle (ör. kullanıcı iptali) bitince
  koşmaz. `test-reviewer` alt ajanının Antigravity kopyası
  `.agents/agents/test-reviewer.md`; `tests/test_harness.py` iki kopyanın gövdesinin aynı kaldığını denetler.
- Testler: bağımsız inceleme bu maddelerin testlerinde, bugünkü kodun doğru davrandığı girdilerle öldürülebilen 30 sağ
  kalan mutant buldu (kod hatası değil, test boşluğu). Eklenen testler:
  - Hook'larda Claude Code çıktıları (PreToolUse reddi, Stop'ta `block` ve `stop_hook_active`, SessionStart), iki
    ajanın olay-betik eşlemesi, var olan `.asc`'nin reddi ve komutun platformun kabuğuyla okunması.
  - `compare_circuits` uyarıları ve ölçüm satırının tanımına bağlanması; `.model`, alt devre kapsamı, `.options`
    değerinin sayı olarak karşılaştırılması, `.option`, `.backanno`.
  - Adım başına zaman ekseni ve iki kılavuzdaki sayıların aynılığı.
  - ADI çarpan tablosundan kurulan bağımsız oracle'lı bir Hypothesis testi.

  Yeni gerçek kayıtlar `ref26_cmp_meas_fail`, `ref26_cmp_step_c` (`examples/14` `compare`); kataloğa 28 mutant
  ("inceleme 11-11"). Açık kalan biri: `.raw`'da yalnız harf büyüklüğüyle ayrışan iki iz. LTspice'ta adlar büyük/küçük
  harfe duyarsız olduğundan (ADI "Node Naming") böyle bir kayıt beklenmiyor.

Bağımsız inceleme (2026-11-08) düzeltmeleri:

- Güvenlik, `simulate_monte_carlo`: toleranslı `.param` değeri `re.sub`'ın yerine koyma şablonuna gömülüyordu. Şablon
  değerdeki `\n` kaçışını satır sonuna çevirir: oluşturulurken tek `.param` satırı olan metin Monte Carlo netlistinde
  `.wave` gibi bir direktif olup denetlenmeden LTspice'a gidebiliyordu. Değer artık dilimle konur ve Monte Carlo
  netlisti LTspice'tan önce yeniden denetlenir.
- Güvenlik, `file_access_problems(content, kind)`: şema mı netlist mi olduğu içerikten tahmin edilmez. Araçlar yazdıkları
  dosyanın türünü verir (`"netlist"`, `"asc"`), varsayılan `"auto"` iki biçimde de tarar. Eskiden BOM'lu, sekmeli, küçük
  harfli ya da `SHEET`'siz şemanın direktifleri, başlığı `Version` olan netlistin satırları denetimden geçmiyordu.
- `check_design_safety` steplenmiş koşumda her ölçümün en kötü adımına bakar; bir adımda başarısız ölçüm bileşeni
  UNCHECKED yapar. Eskiden adımların ortalamasını kullanıyordu: sınırı aşan bir köşe varken PASS ya da MARGINAL verebilirdi.
- Steplenmiş `.meas` istatistikleri (ve `measurements` özeti) yuvarlanmaz; dalga özeti ve E serisi farkı anlamlı
  basamağa yuvarlanır. Ondalığa yuvarlama ns, µA ve pF düzeyindeki değerleri 0 gösteriyordu (`tau` = 0.000999668 s
  istatistikte 0.001 oluyordu).
- `.ferret` ayrıca denetlenmez: LTspice 26.1.1 "This directive is no longer supported" der, ağa ve diske dokunmaz (ölçüldü).
- `cleanup_workspace(max_age_seconds=0)` belgedeki gibi hepsini siler. Windows'ta Python 3.12'nin saati 15,6 ms adımlı;
  az önce yazılan dosyanın zaman damgası saatin ilerisinde kalınca dosya atlanıyordu (400 dosyanın 45'inde, ölçüldü).
  Haftalık işte `test_files_that_cannot_be_deleted_are_reported_not_raised` bu yüzden rastgele düşüyordu.

- Ajan skill'leri (`.agents/skills/`, Agent Skills biçimi): `narrative-pptx` (JSON şemadan düzenlenebilir `.pptx`,
  yedi düzen, örnek şema `assets/example_spec.json`, geometri ve görsel denetim) ve `explainer-gif` (genel tarama,
  koyu ışımalı tarama ve eğri ailesi geçişi arketipleri, HTML/WebGL sahnesi yakalama, GIF doğrulayıcı). Claude Code
  için `.claude/skills/` altında aynı önbilgiyi taşıyan yönlendirmeler. Bağımlılıklar `pip install -e ".[media]"`
  (python-pptx, Pillow); `dev` bunu ve SKILL.md önbilgisini denetleyen PyYAML'ı içerir. Skill'lerin testleri ve
  mutantları: `tests/test_skills.py`, `scripts/mutants.py` ("skill 11-03", "reviewer 11-07").
- explainer-gif okuma süresi alt sınırı iki yerde deliniyordu: kelime payının üst sınırı (2700 ms) daha büyük bir
  `min_dwell_ms`'yi eziyordu; eksik süre en yakın 10 ms'ye yuvarlanınca metin alt sınırın 10 ms'ye kadar altında
  kalabiliyordu (komşulara bölmede `round(2.5) = 2`). HTML/WebGL yakalayıcısında sanal saat hiç kurulmuyordu
  (`add_init_script` yalnızca gezinmede çalışır, sahne `set_content` ile yükleniyordu).
- explainer-gif `adaptive_event_samples`: birbirine ya da uçlara yakın `snap_points` kayboluyordu (iki an aynı örneğe
  düşüyor, uç sıfırlaması ilk ve son örneğe yakın anı siliyordu), GIF'te olay anı tam kareye düşmüyordu. Her an artık
  ayrı bir iç örneğe düşer; iç örneklere sığmayan anlar `ValueError` verir.
- HTML/WebGL yakalayıcısı sahneyi ağ kapalı çalıştırır (`offline=True`): sahne belgeye göre kendi kendine yeter, ama
  kodda engel yoktu; dış adreslere script, fetch ve WebSocket isteği atabiliyordu.
- narrative-pptx `validate_deck` PowerShell'i tam yoluyla başlatır: yalın ad, sistem klasöründen önce çalışma klasöründeki
  `powershell.exe`'yi çalıştırırdı.
- `scripts/mutants.py`: öldüren testi LTspice'ın kurulu verisine bakan üç mutant, veri yokken koşulmaz ve `ATLANDI` diye
  yazılır. Haftalık iş bu yüzden kırmızıydı (316/319) ve sonraki izolasyon adımına hiç geçemiyordu.
- `examples/19_simulation_to_slides.py`: RC basamak yanıtından (tek değişken R) HTML rapor, iki GIF ve `.pptx`;
  bütün sayılar `.meas`'ten, çıktılar denetimden geçer.
- narrative-pptx: `spec_warnings` sığmayan kartları ve kalan `⟨...⟩` yer tutucularını bildirir; varsayılan
  etiketler sunumun diline göre (İngilizce sunumda "MECHANISM", "▶ LIVE GIF").
- `verify-review` skill'i `.agents/skills/`'e taşındı (Antigravity de görür); `.claude/skills/` yönlendirmedir.
- Türkçe sunumda (`"language": "tr"`) büyük harfe çevrilen çip ve rozetlerde i -> İ ("GEÇİŞ", eskiden "GEÇIŞ").

- `run_netlist` / `run_sweep`: dosya yoluyla verilen devre kendi klasöründe koşuyor, kopya ve çıktıları çalışma alanına
  taşınıyor. Eskiden kopya çalışma alanında koşuluyordu: şemanın yanındaki model dosyası (göreli `.include`/`.lib`)
  "File not found" verdi, yanındaki sembol netlistten uyarısız düştü ve koşum yanlış devreyle başarılı göründü
  (LTspice 26.1.1; `examples/12` §10).
- `providers.from_anthropic` / `to_anthropic`: Claude'un düşünme blokları (ve `fallback` blokları) değiştirilmeden geri
  gidiyor ("preserved thinking"); `AutonomousCircuitAgent` yanıtın sağlayıcıya özgü alanlarını geçmişte tutuyor.
  Eskiden düşünme blokları her turda atılıyordu. Akışlı yanıtta çıktının ortasında başka modele geçilirse son
  `fallback` bloğundan önceki thinking ve tool_use blokları geri gönderilmiyor, sınırdan önceki araç çağrısı
  yürütülmüyor (Anthropic belgeleri, "Echoing fallback turns back").
- `AutonomousCircuitAgent(system_prompt=...)` ve İngilizce sistem istemi `CIRCUIT_DESIGNER_SYSTEM_PROMPT_EN`.
- README: Claude ile eksiksiz döngü, kendi şemasını koşma, LTspice'ın kendi MCP sunucusundan farkı, modelin gördüğü
  metinlerin dili ve araç katmanına model dosyası verme.
- Testler: iş nesnesi testi Windows venv'inde kırılıyordu (venv başlatıcısı ikinci süreç açar).
- Geliştirme: mypy (`<2.5`) ve ruff (`<0.18`) için üst sürüm sınırı; ilk commit'in CI'ı yeni mypy sürümüyle kırılmıştı.
- Örnek 05'in gerekçe metni simüle edilen değerleri yazıyor; `interactive_designer` başlığı dil modeli
  kullanmadığını söylüyor.

## 1.4.0 — 2026-10-24

İlk açık kaynak yayın (GPL-3.0-or-later). Depo kütüphanenin bu sürümdeki hâliyle başlar; önceki geliştirme geçmişi
taşınmadı.

- `ltspice_llm`: LTspice'ı arayüzsüz çalıştıran adaptör (`run_netlist`, `run_sweep`, `run_batch`; eşzamanlı
  koşumlarda kilitlenme koruması), `.log`/`.raw` ayrıştırıcıları, dil modeli araçları ve sağlayıcı dönüştürücüleri
  (OpenAI, Anthropic, Gemini: araç şeması, istek ve yanıt biçimi), yakınsama teşhisi, E serisi kuantalama, `.asc` şema okuma/yazma, PCB parazitikleri ve HTML simülasyon
  raporu.
- `examples/`: 14 örnek. 12 ve 15-18, kütüphanedeki düzeltmelerin LTspice 26.1.1 ölçümleri ve raporları; belgelerdeki
  sayılar bu betiklerden gelir.
- `tests/`: çoğu LTspice'sız koşan testler, gerçek LTspice kayıtları (`tests/data`), use case akış denetimi
  (`scripts/flows.py`), test izolasyonu (`scripts/isolation.py`) ve mutant kataloğu (`scripts/mutants.py`).
- Güvenlik: `SECURITY.md` (özel bildirim kanalı ve kapsam). Dil modelinin netlistindeki dosya erişimi denetimi ortam
  değişkenli yolları da reddediyor (LTspice 26.1.1 `.include %VAR%\...` yolunu açıyor, `examples/12` S3). HTML raporu
  ağdan yazı tipi yüklemiyor. `tests/data`'daki kayıtlar kayıt makinesinin yolunu taşımıyor.
