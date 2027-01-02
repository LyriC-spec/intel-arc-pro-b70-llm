# Sprachmodelle auf der Intel Arc Pro B70 (Kurzfassung)

Erfahrungen und Messwerte aus drei Monaten Betrieb von `llama.cpp` (SYCL) auf der
**Intel Arc Pro B70** (32 GB, Battlemage), als eGPU über Thunderbolt/USB4, mit
Stromsparen und seit Dezember mit zwei Karten hinter einem Endpunkt. Die
ausführliche Fassung ist englisch: [README.md](README.md).

**[Ornith, Muse, Qwen3.8 und Inkling auf der B70](benchmarks/b70-tuning-2027-01/README.md)** (1.–2. Januar 2027).
Ornith 1.5 schrieb bei kurzen Eingaben 210 statt 146 Token/s. Bei 86.000 Eingabetoken
kostete das Einlesen fast so viel Zeit, wie das Modell beim Schreiben von 500 Token einsparte.
Mit variabler Entwurfslänge schrieb Muse 1.5 im Test 7,3 % schneller. Nach zwei Änderungen an SYCL
brauchte Qwen3.8 27B für das Einlesen kurzer Texte 25 bis 26 % weniger Zeit. Bei Inkling 2 Mini
blieben wir bei zwei DSpark-Vorschlägen und einer Microbatch-Größe von 1.024.
Der Bericht enthält 126 Einzelmessungen und die zusammengefassten Ergebnisse für Inkling.

**[SYCL-Kerne von JF3Env mit unserem Stand vereint](benchmarks/merged-sycl-build/README.md)** (30.12.2026).
Gegenüber unserem vorherigen gepatchten Stand schreibt Qwen4 nach 9K Eingabetoken 246 statt
113 Token/s und liest 86K mit 2.189 statt 1.308 Token/s ein. Die neuen Kerne für Qwen4 stammen von
[JF3Env](https://github.com/ggml-org/llama.cpp/issues/35954). Sechs Modelle, auch mit dem, was langsamer wurde.

[Welche Qwen-Modelle verwenden bei 240k noch alte Funktionsnamen?](benchmarks/dual-b70-usb4-80b/api-revisions/README.md) (29.12.2026). Qwen3-Next griff bei zwei von vier langen Aufgaben auf die alte Funktion zurück. Coder-Next nutzte in allen 24 Antworten die aktuelle Schnittstelle. Fehlende Importe und Markdown sind getrennt ausgewertet.

[Qwen3-Coder-Next mit 512k und einer Million Token](benchmarks/dual-b70-usb4-80b/coder-yarn/README.md) (28.12.2026). Mit YaRN und Q8 für den KV-Cache passte eine Million Token auf zwei B70. Coder-Next lieferte 16,44 Token/s und 16 von 28 richtige Angaben. Bei Qwen4 stimmten alle 28.

[Qwen3-Coder-Next und Qwen4-35B auf zwei B70](benchmarks/dual-b70-usb4-80b/coder-next/README.md) (28.12.2026). Beide lösten zwei von sechs Programmieraufgaben direkt und vier nach Entfernen der Markdown-Zeilen. In den beiden längsten identischen Journalen gab Coder-Next sieben veraltete Codes aus, Qwen4 keinen.

[Qwen4-35B mit 512k und einer Million Token auf zwei B70](benchmarks/dual-b70-usb4-80b/long-qwen4/README.md) (28.12.2026). Alle 16 Änderungen stimmten. Bei 512k verwechselte das Modell einmal zwei Orte. Bei einer Million Token stimmten alle 28 Felder. Eine Liste dauerte mit FP16 rund 70 Minuten.

[Dense und MoE auf zwei B70 im Vergleich](benchmarks/dual-b70-usb4-80b/dense-vs-moe/README.md) (27.12.2026). Qwen3.8-27B und Qwen4-35B erkannten alle 120 Änderungen in denselben 30 Journalen. Bei den zwei längsten Texten brauchte Qwen4 im Mittel 298 Sekunden und das 27B 472 Sekunden. Qwen3-Next-80B war nach 247 Sekunden fertig und übersah sieben von acht Änderungen.

[Ab wann übernimmt Qwen3-Next 80B alte Codes?](benchmarks/dual-b70-usb4-80b/revision-test/README.md) (26./27.12.2026). Bei 32k, 64k, 96k, 112k und 120k Eingabetoken erkannte das Modell alle Änderungen. Bei 128k gab es in einem der vier Testjournale alle vier alten Codes zurück. Die anderen drei Journale waren fehlerfrei.

[Ein 80B-Modell auf zwei B70 über USB4 und USB4 v2](benchmarks/dual-b70-usb4-80b/README.md) (26.12.2026). Qwen3-Next-80B-A3B brauchte für eine Suchaufgabe mit 16k Eingabetoken auf beiden Karten zusammen **11,92 Sekunden**. Auf der vorderen Karte mit einem Teil der Experten im Arbeitsspeicher waren es **70,68 Sekunden**. Bei Qwen4 war eine Karte allein schneller.

[Qwen4-35B-A3B mit 256k Kontext](benchmarks/qwen4-mtp-dflash-256k/README.md) (26.12.2026). Nach 240.000 Eingabetoken gab die B70 die Liste mit DFlash-2 Q8 und drei Vorschlägen mit **84,89 Token/s** aus. Die beiden T4 erreichten mit sieben MTP-Vorschlägen **71,11 Token/s**. Beim ersten Durchlauf zählte vor allem die Zeit zum Einlesen.

[Qwen4-35B-A3B mit MTP und IncoAI DFlash-2](benchmarks/qwen4-mtp-dflash/README.md) (26.12.2026). Bei der Ausgabe einer Liste mit sieben MTP-Vorschlägen erreichte die B70 über USB4 v2 bei 4k **171,08 Token/s**, die beiden T4 zusammen **95,09**. Bei 120k lagen die T4 mit **82,56 Token/s** vor der B70 mit **65,70**. Die B70 las das Dokument schneller ein und lieferte die Antwort 37 Sekunden früher.

**[Qwen3.8-27B mit MTP und DFlash-2 auf einer B70 und zwei Tesla T4](benchmarks/qwen38-mtp-dflash/README.md)** (26.12.2026).
Bei rund 120.000 Eingabetoken erzeugte die B70 über USB4 v2 mit sieben MTP-Vorschlägen
45,67 Token/s, die T4 zusammen 32,78. Für das neue Dokument einschließlich der kurzen
Antwort brauchte die B70 mit DFlash Q4 und drei Vorschlägen 208 Sekunden.
Die beiden T4 waren ohne Vorschläge mit 457 Sekunden am schnellsten.
[Alle acht Einstellungen und Messwerte](benchmarks/qwen38-mtp-dflash/paired.csv).

[DFlash-2 mit 3 oder 15 Vorschlagstoken bei 256K und 512K](https://github.com/LyriC-spec/tesla-t4-llm-benchmarks/blob/main/benchmarks/muse-glimmer-1m/dflash15.md).
Mit 15 Vorschlägen schrieben die beiden T4 rund 49 % und 20 % schneller,
die B70 dagegen 23 % und 43 % langsamer.

**[Muse Glimmer 1.5 mit DFlash-2 und einer Million Eingabetoken](https://github.com/LyriC-spec/tesla-t4-llm-benchmarks/tree/main/benchmarks/muse-glimmer-1m)** (24.12.2026).
Die beiden T4 erreichten mit Q8-KV-Cache beim Schreiben im Mittel 9,64 Token/s,
eine Arc Pro B70 kam auf 22,86 Token/s. Beide Systeme beantworteten in zwei
Durchläufen jeweils alle 14 Fragen zum künstlichen Betriebsjournal richtig.
Die erste Antwort dauerte auf den T4 rund 119 Minuten, auf der B70 rund 48 Minuten.

**[USB4 mit 40 und 80 Gbit/s im Vergleich](benchmarks/b70-usb4-40-vs-80/README.md)** (23.12.2026).
Bei warmem Dateicache war Qwen3.8 27B nach 8,74 bzw. 5,71 Sekunden bereit.
Nach 9.500 Eingabetoken erzeugten die Karten ohne MTP 24,68 bzw. 24,69 Token/s.
Mit den Expertengewichten der ersten acht Ornith-Schichten im RAM kam das erste
Token nach 13,42 bzw. 8,40 Sekunden.
[Messdaten](benchmarks/b70-usb4-40-vs-80/runs.csv) · [Einstellungen und Ablauf](benchmarks/b70-usb4-40-vs-80/method.md)

**[Qwen4 mit der PLE-Tabelle im Arbeitsspeicher](benchmarks/qwen4-ple-usb4/README.md)** auf denselben beiden Karten.
Alle Experten lagen im Grafikspeicher. Am 80-Gbit/s-Anschluss war der Server im
paarweisen Vergleich 3,71 Sekunden früher bereit. Bei geladenem Modell und 86.000
Eingabetoken kam das erste Token 0,30 Sekunden früher. Beide Werte sind Mediane aus sechs Paaren.
[Messdaten](benchmarks/qwen4-ple-usb4/runs.csv) · [Einstellungen](benchmarks/qwen4-ple-usb4/README.md#hardware-build-and-model)

[Qwen4 auf einer B70](docs/qwen4-expert-offloading.md) lief mit der PLE-Tabelle
im RAM und allen Experten auf der Karte. Als wir die Experten aller 41 Schichten
auf die CPU verlagerten, sank die Ausgabe von 73,9 auf 38,8 Token/s.

[Muse Glimmer 1.5 mit bis zu 971.000 Eingabetoken](benchmarks/muse-glimmer-1m/README.md)
lief auf einer B70. **Eine Million Token Kontext ging in diesem Aufbau nur mit
Q8 für den KV-Cache.** Die Gewichte blieben Q4. Bei 1M erreichte das Modell
13 und 12 von 14 Punkten. Bei 512K mit Q8 bestanden beide Läufe den Suchtest.

**[Welches lokale Modell zum Programmieren?](docs/local-coding-models.md)** (24.12.2026, englisch).
Fünf Modelle an kleinen Projekten mit versteckter Prüfung: Muse Glimmer 1.5 löste 18 von 18 in 820 Sekunden,
Qwen4 17 von 17 in 1.458 Sekunden. Kleiner eigener Test, keine allgemeine Rangliste.

**[AG02 an einem AMD-Rechner nur mit zwei PCIe-Leitungen](docs/hardware-egpu.md#ag02-on-an-amd-usb4-host-pcie-x2-instead-of-x4)** (24.12.2026, englisch).
Im Kreuztest mit zwei Karten, zwei Gehäusen und zwei Rechnern trat es nur mit dem AG02 am AMD-Rechner auf (das AG03
haben wir dort nicht probiert). Die Ausgabe war in je einem Lauf gleich schnell (rund 54 Token/s), allerdings mit
verschiedenen Karten und Rechnern.

**Zu den Patches:** Alle Zahlen sind als „Upstream“ (mit normalem llama.cpp nachstellbar)
oder „gepatcht“ gekennzeichnet. Mit aktuellem llama.cpp braucht keines der Modelle hier einen
Patch, um zu laufen, und den meisten bringt einer nichts. Ausnahmen sind GLM-4.7 Flash
(schreibt 1,8- bis 3,2-mal so schnell) und Inkling 2 Mini (liest 36 bis 88 % schneller ein).
Unsere Patches gegen `b13537` liegen unter
[patches/llama.cpp/b13537/](patches/llama.cpp/b13537/), ohne Gewähr: vier Fehlerkorrekturen,
die für jede Intel-Karte gelten dürften, und fünf für das Tempo, nur auf der B70 getestet.

**Korrektur (23.12.2026):** Hier stand, Inkling 2 Mini laufe mit Upstream-SYCL gar nicht.
Das war ungenau und ist überholt: Ältere Stände rechneten die Attention auf der CPU und
waren sehr langsam, seit #34061 (12.12.2026) läuft Inkling auch ohne unsere Patches auf der
Karte.

## Das Wichtigste

* **Ohne vollen 32-GiB-BAR ist die Karte unsichtbar.** Mit kleinerem BAR bindet
  `xe` zwar, aber Level Zero lehnt die Karte ab. An Thunderbolt-Rechnern ist das
  eine Frage der Adressfenster (`pci=realloc,hpmmioprefsize=48G`), nicht des
  BIOS-Schalters. [docs/hardware-egpu.md](docs/hardware-egpu.md)
* **Beim Laden lohnt sich der schnellere Anschluss.** Im älteren Vergleich
  zwischen AG02 und Core X lag die Ausgabe bei 44,9 und 45,0 Token/s.
  Der neue Test mit zwei AG03 trennt Ladezeit, Eingabeverarbeitung und Ausgabe.
  Ein Vergleich mit internem PCIe steht aus.
* **Tempo mit Upstream-llama.cpp** (b13537, Ausgabe kurz / nach 9K / bei 80K):
  Ornith 1.5 35B 111 / 103 / 66, Nemotron 3.5 mit MTP 118 / 122 / 67, Qwen4 35B
  64 / 66 / 52, Muse Glimmer 1.5 mit DFlash 58 / 61 / 53, Qwen3.8 27B mit MTP 52 / 54 / 32,
  Gemma 4 31B mit MTP 60 / 62 / 48, Inkling 2 Mini mit DSpark 58 / 57 / 45, GLM-4.7 Flash
  55 / 39 / 10 (gepatcht 98 / 82 / 32). Beide Stände nebeneinander und Werte mit
  `llama-bench` zum Vergleich mit anderen Karten: [docs/benchmarks.md](docs/benchmarks.md).
* **Spekulatives Decoding ist der größte Hebel:** MTP bei Qwen3.8 1,9-fach, bei
  Gemma 4 31B 2,3-fach, DFlash bei Muse Glimmer 1,7-fach; `ngram-mod` beim
  Abschreiben mit kleinen Änderungen rund fünffach.
* **KV `q8_0` ist seit November schneller als f16** (dichte Modelle bei 86K
  +23 bis +37 %). Im September war es umgekehrt. Alte Regeln neu messen.
  [docs/kv-cache-and-speculative.md](docs/kv-cache-and-speculative.md)
* **Stromsparen:** Nach 5 Minuten entladen, eine Minute später Karte und Gehäusebrücke vom PCI abmelden,
  Gehäuse per Steckdose aus: 69 W → 0 W. Erste Antwort nach dem Wecken in 18–27 s.
  Skripte (Init mit vollem BAR, Schläfer, Weck-Wrapper) unter [scripts/](scripts/).
* **Nie einen rechnenden llama-server hart beenden:** Das löste zwei Engine-Resets aus.
* **Leistungsgrenze statt Temperatur:** Unter Dauerlast hängt die Karte an 230 W.
  Am heißesten wird der VRAM (92 °C), nicht der Chip.
* **llama.cpp meldet keinen Fehler, wenn ein Modell nicht passt**, sondern lagert über
  den Treiber in den Hauptspeicher aus und läuft mit etwa 1 % Tempo. Mindestens
  1,5 GiB frei lassen. [docs/operations.md](docs/operations.md)
* **Zwei Karten, ein Endpunkt:** ein llama-swap mit Router `matrix`, jedes Modell als
  Zwilling hinter einem `spillover`-Selector, die dritte gleichzeitige Anfrage bekommt
  sofort HTTP 429. Unsere zwei Patches für llama-swap (ruhendes Modell zuerst verdrängen;
  kleine Anfragen ohne Werkzeuge wie der Sitzungstitel bleiben auf der laufenden Karte,
  ein gewähltes Modell weckt also nur eine Karte) liegen unter
  [patches/llama-swap/](patches/llama-swap/), eine Config mit 9 Einträgen unter
  [examples/llama-swap-two-cards-full.yaml](examples/llama-swap-two-cards-full.yaml).

Gemessen auf eigener Hardware (Minisforum MS-02 Ultra, Gehäuse Aoostar AG02 und
Razer Core X), ausgewertet mit Hilfe von KI-Assistenten. Kleine Stichproben, deutsche
Testtexte; Einzelheiten zu den Grenzen im englischen README.
