# Sprachmodelle auf der Intel Arc Pro B70 (Kurzfassung)

Erfahrungen und Messwerte aus drei Monaten Betrieb von `llama.cpp` (SYCL) auf der
**Intel Arc Pro B70** (32 GB, Battlemage), als eGPU über Thunderbolt/USB4, mit
Stromsparen und seit Dezember mit zwei Karten hinter einem Endpunkt. Die
ausführliche Fassung ist englisch: [README.md](README.md).

**[USB4 mit 40 und 80 Gbit/s im Vergleich](benchmarks/b70-usb4-40-vs-80/README.md)** (23.12.2026).
Bei warmem Dateicache war Qwen3.8 27B nach 8,74 bzw. 5,71 Sekunden bereit.
Nach 9.500 Eingabetoken erzeugten die Karten ohne MTP 24,68 bzw. 24,69 Token/s.
Mit den Expertengewichten der ersten acht Ornith-Schichten im RAM kam das erste
Token nach 13,42 bzw. 8,40 Sekunden.
[Messdaten](benchmarks/b70-usb4-40-vs-80/runs.csv) · [Einstellungen und Ablauf](benchmarks/b70-usb4-40-vs-80/method.md)

**Zu den Patches:** Wir betreiben einen eigenen Patchsatz für llama.cpp. Alle Zahlen
sind als „Upstream“ (mit normalem llama.cpp nachstellbar) oder „gepatcht“
gekennzeichnet. Kurz: Mit aktuellem llama.cpp brauchen die meisten Modelle keine
Patches mehr. Die Ausnahmen sind GLM-4.7 Flash (zwei- bis dreimal so schnell) und
Inkling 2 Mini (liest lange Texte schneller ein). Diese beiden Teile liegen als Diff
gegen `b12809` unter [patches/llama.cpp/](patches/llama.cpp/), ohne Gewähr; der Rest
bleibt privat. [docs/upstream-vs-patched.md](docs/upstream-vs-patched.md)

**Korrektur (23.12.2026):** Hier stand, Inkling 2 Mini laufe mit Upstream-SYCL gar nicht.
Das war ungenau und ist überholt: Ältere Stände rechneten die Attention auf der CPU und
waren sehr langsam, seit #34061 (12.12.2026) läuft Inkling auch ohne unsere Patches auf der
Karte. Mit `b13537` schreibt es etwa gleich schnell wie gepatcht, liest aber 25 % (9,5K) bis
46 % (86K) langsamer ein.

## Das Wichtigste

* **Ohne vollen 32-GiB-BAR ist die Karte unsichtbar.** Mit kleinerem BAR bindet
  `xe` zwar, aber Level Zero lehnt die Karte ab. An Thunderbolt-Rechnern ist das
  eine Frage der Adressfenster (`pci=realloc,hpmmioprefsize=48G`), nicht des
  BIOS-Schalters. [docs/hardware-egpu.md](docs/hardware-egpu.md)
* **Beim Laden lohnt sich der schnellere Anschluss.** Im älteren Vergleich
  zwischen AG02 und Core X lag die Ausgabe bei 44,9 und 45,0 Token/s.
  Der neue Test mit zwei AG03 trennt Ladezeit, Eingabeverarbeitung und Ausgabe.
  Ein Vergleich mit internem PCIe steht aus.
* **Tempo mit Upstream-llama.cpp** (b12809, Ausgabe kurz / nach 9,5K / bei 86K):
  Ornith 1.5 35B 104 / 97 / 63, Nemotron 3.5 30B 107 / 102 / 69, Qwen3.8 27B mit MTP
  58 / 49 / 35, Gemma 4 31B mit MTP 65 / 58 / 51, GLM-4.7 Flash 44 / 33 / 10
  (gepatcht 91 / 79 / 34).
* **Spekulatives Decoding ist der größte Hebel:** MTP bei Qwen3.8 1,9-fach, bei
  Gemma 4 31B 2,3-fach, DFlash bei Muse Glimmer 1,7-fach; `ngram-mod` beim
  Abschreiben mit kleinen Änderungen rund fünffach.
* **KV `q8_0` ist seit November schneller als f16** (dichte Modelle bei 86K
  +23 bis +37 %). Im September war es umgekehrt. Alte Regeln neu messen.
  [docs/kv-cache-and-speculative.md](docs/kv-cache-and-speculative.md)
* **Stromsparen:** Nach 10 Minuten entladen, Karte und Gehäusebrücke vom PCI abmelden,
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
  [patches/llama-swap/](patches/llama-swap/), die Config mit allen 13 Modellen unter
  [examples/llama-swap-two-cards-full.yaml](examples/llama-swap-two-cards-full.yaml).

Gemessen auf eigener Hardware (Minisforum MS-02 Ultra, Gehäuse Minisforum AG02 und
Razer Core X), ausgewertet mit Hilfe von KI-Assistenten. Kleine Stichproben, deutsche
Testtexte; Einzelheiten zu den Grenzen im englischen README.
