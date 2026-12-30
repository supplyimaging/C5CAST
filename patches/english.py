#!/usr/bin/env python3
"""English wording for the console messages of the original beacon firmware (Photoluis / IZ7PDX, GPL-3.0), whose text is Italian.
apply_patches.py uses this table. Only whole text strings are swapped: comments, command names and program logic stay as they were.
Left: the string exactly as it stands in the C source. Right: the English. Safe to run again."""
import re

TABLE = r'''
rate non disponibile => rate not available
memoria => out of memory
grado BCH => BCH degree
rate troppo basso per la memoria LDPC => rate too low for the LDPC memory
ERR partizione symbols\n => ERR symbols partition\n
ERR file di prova assente\n => ERR test file missing\n
corto  => short 
normale => normal
ERR memoria\n => ERR out of memory\n
S2TEST %s %-4s pilot %d: %s  (BCH %u us, LDPC %u us, mappatura %u us per frame) => S2TEST %s %-4s pilot %d: %s  (BCH %u us, LDPC %u us, mapping %u us per frame)
corto   => short  
UGUALE => SAME
DIVERSO => DIFFERENT
  primo byte diverso %u =>   first different byte %u
S2TEST %d/%u casi uguali al codificatore di riferimento\n => S2TEST %d/%u cases match the reference encoder\n
nessun file ES => no ES file
file ES vuoto => empty ES file
corpo => body
%s (GPIO gia' usato) => %s (GPIO already in use)
WEB configurazione applicata\n => WEB settings applied\n
WEB configurazione %s\n => WEB settings %s\n
salvata => saved
NON salvata => NOT saved
WEB STOP/CONFIG richiesto\n => WEB STOP/CONFIG requested\n
WEB CW START: riavvio in CW (%s)\n => WEB CW START: restarting in CW (%s)\n
portante => carrier
WEB START: riavvio e ciclo dalla banda 13 cm\n => WEB START: restarting, cycle begins on 13 cm\n
WEB telefono collegato all'access point\n => WEB phone connected to the access point\n
WEB access point \"%s\" attivo: http://192.168.4.1\n => WEB access point \"%s\" active: http://192.168.4.1\n
WEBTEST ERR socket (memoria?)\n => WEBTEST ERR socket (out of memory?)\n
WEBTEST ERR memoria\n => WEBTEST ERR out of memory\n
WEBTEST ERR nessuna risposta (%d)\n => WEBTEST ERR no reply (%d)\n
WEBTEST OK %d byte: %s\n => WEBTEST OK %d bytes: %s\n
layout della configurazione v5 cambiato => layout of the v5 settings has changed
layout della configurazione v6 cambiato => layout of the v6 settings has changed
 non disponibile: 333000\n =>  not available: 333000\n
CONFIG quarzo %s%d.%02d ppm (13cm %+ld Hz, 6cm %+ld Hz)\n => CONFIG crystal %s%d.%02d ppm (13cm %+ld Hz, 6cm %+ld Hz)\n
nessuno => none
CONFIG antenna 13cm %s%s  6cm %s%s  PTT %s  GPIO esterni attivi %s  STOP %s (a massa)\n => CONFIG antenna 13cm %s%s  6cm %s%s  PTT %s  external GPIOs active %s  STOP %s (to ground)\n
alti => high
bassi => low
CONFIG compensazione termica %s, pre-centraggio DVB-S2 %s, regime %d.%d C\n => CONFIG thermal compensation %s, DVB-S2 pre-centring %s, steady state %d.%d C\n
CONFIG CW %s %s amp %d max %u s  Morse %u wpm pausa %u s portante %u s testo \"%s\"\n => CONFIG CW %s %s amp %d max %u s  Morse %u wpm pause %u s carrier %u s text \"%s\"\n
PAUSA => PAUSE
BEACON riavvio -> %s (banda %s, ciclo % => BEACON restart -> %s (band %s, cycle %
BEACON parte tra %u s (un tasto sulla seriale, BOOT o GPIO STOP a massa annulla)\n => BEACON starts in %u s (any serial key, BOOT or GPIO STOP to ground cancels)\n
BEACON annullato: modo configurazione\n => BEACON cancelled: configuration mode\n
BEACON pausa %u s (un tasto sulla seriale, BOOT, GPIO STOP a massa o STOP dalla dashboard ferma il beacon)\n => BEACON pause %u s (any serial key, BOOT, GPIO STOP to ground or STOP on the dashboard stops the beacon)\n
BEACON GPIO STOP a massa: nessuna TX\n => BEACON GPIO STOP to ground: no TX\n
BEACON ERR frequenza % => BEACON ERR frequency %
 kHz (quarzo %d/100 ppm)\n =>  kHz (crystal %d/100 ppm)\n
BEACON ciclo % => BEACON cycle %
 MHz %u s (BOOT ferma)\n =>  MHz %u s (BOOT stops)\n
BEACON fine TX: frame % => BEACON end of TX: frames %
 ritardo max % =>  max delay %
 sforamenti % =>  overruns %
BEACON fermato con BOOT o GPIO STOP\n => BEACON stopped by BOOT or GPIO STOP\n
PAUSA dopo %s, ciclo % => PAUSE after %s, cycle %
CONFIG (beacon fermato) => CONFIG (beacon stopped)
BEACON fermato: modo configurazione\n => BEACON stopped: configuration mode\n
ERR avvio RF: %s = %s\n => ERR RF start: %s = %s\n
RF banco B (48 KB) prestato al heap fino al prossimo riavvio\n => RF bank B (48 KB) lent to the heap until the next restart\n
ERR banco B prestato al heap (dashboard): per trasmettere usare BEACON o START (riavvio)\n => ERR bank B lent to the heap (dashboard): to transmit use BEACON or START (restarts)\n
XC segmento: T0 %.1f C, deriva prevista %+ => XC segment: T0 %.1f C, expected drift %+
 ppb, applicati %+ =>  ppb, applied %+
OK xc %s (CW sempre, DVB-S2 %s) ppb %+ => OK xc %s (CW always, DVB-S2 %s) ppb %+
 tau %.1f %.1f s | T prevista %.1f %.1f %.1f %.2f\n =>  tau %.1f %.1f s | expected T %.1f %.1f %.1f %.2f\n
pre-centrato => pre-centred
 kHz tasto %d ctrl %08 =>  kHz key %d ctrl %08
BOOT o GPIO STOP => BOOT or GPIO STOP
tempo massimo => time limit
fine => finished
CW gia' in corso => CW already running
dashboard attiva in questo avvio: usare LAB => dashboard active since this start: use LAB
memoria LP => low-power memory
monoscopio => test card
partizione symbols => symbols partition
file ES assente => ES file missing
lettura strisce => strip read
memoria strisce => strip memory
cancellazione strisce => strip erase
composizione strisce => strip composition
scrittura strisce => strip write
mmap strisce => strip mmap
OVL striscia %s \"%s\": % => OVL strip %s \"%s\": %
 byte CRC32 %08 =>  bytes CRC32 %08
 (gia' in flash) =>  (already in flash)
 (scritta) =>  (written)
monoscopio senza sovrimpressione (PDXES001) => test card without overlay (PDXES001)
banco B prestato al heap: usare BEACON o START (riavvio) => bank B lent to the heap: use BEACON or START (restarts)
S2 monoscopio %s (0x%06 => S2 test card %s (0x%06
per SR bassi => for low SR
SR non realizzabile => SR not achievable
 fasi x % =>  phases x %
 parole (+% =>  words (+%
S2 mux: PES in ritardo % => S2 mux: late PES %
), massimo % => ), maximum %
CW fine: %s\n => CW ended: %s\n
frequenza => frequency
 kHz) amp %d %u wpm pausa %u s portante %u s  =>  kHz) amp %d %u wpm pause %u s carrier %u s 
manipolazione %s testo \"%s\" max %u s (stop: CW OFF, BOOT, GPIO STOP)\n => keying %s text \"%s\" max %u s (stop: CW OFF, BOOT, GPIO STOP)\n
TX CW portante %s % => TX CW carrier %s %
(A SECCO: nessuna RF)\n => (DRY RUN: no RF)\n
A SECCO => DRY RUN
CW GPIO STOP a massa: nessuna TX\n => CW GPIO STOP to ground: no TX\n
heap libero %u  min %u  _iram_end %p  _data_end %p  _bss_end %p  (limite 0x40820000)\n => free heap %u  min %u  _iram_end %p  _data_end %p  _bss_end %p  (limit 0x40820000)\n
OK ant %d letto %d\n => OK ant %d read %d\n
RX %u MHz  n %u  scritte %u  durata % => RX %u MHz  n %u  written %u  duration %
medie16 I %lld Q %lld  potenza16 %lld\n => mean16 I %lld Q %lld  power16 %lld\n
prime parole: => first words:
ATTENZIONE: radio non inizializzata, solo comandi di servizio\n => WARNING: radio not initialised, service commands only\n
BEACON modo configurazione\n => BEACON configuration mode\n
BEACON doppia accensione: modo configurazione (nessuna TX)\n => BEACON double power-on: configuration mode (no TX)\n
BEACON GPIO%d STOP a massa: modo configurazione (nessuna TX)\n => BEACON GPIO%d STOP to ground: configuration mode (no TX)\n
ATTESA prima del beacon => WAITING before the beacon
BEACON partenza automatica OFF (SET auto 1, SAVE per abilitarla)\n => BEACON automatic start OFF (SET auto 1, SAVE to enable it)\n
LAB: access point spento, comandi di prova disponibili (riavvio = dashboard)\n => LAB: access point off, test commands available (restart = dashboard)\n
\nPDX ESP32-C5 %s pronto (nessun comando trasmette)\n => \nPDX ESP32-C5 %s ready (not transmitting)\n
ERR cw in corso: CW OFF prima\n => ERR cw running: CW OFF first\n
OK txarm: i comandi REFTONE/DACP trasmettono\n => OK txarm: the REFTONE/DACP commands now transmit\n
DIFF +%03x riposo %08 => DIFF +%03x idle %08
 corsa %08 =>  running %08
SERIE +%03x ogni %u cicli: => SERIES +%03x every %u cycles:
ERR non armato (TXARM)\n => ERR not armed (TXARM)\n
intervalli % => intervals %
 riempimento max % =>  max fill %
 cicli (budget %u) ritardo scambio max % =>  cycles (budget %u) max swap delay %
OK set (SAVE per salvare)\n => OK set (SAVE to keep it)\n
ERR %s: GPIO gia' usato da un'altra funzione\n => ERR %s: GPIO already used by another function\n
OK s2ltest frame uguali % => OK s2ltest matching frames %
/%u simboli diversi % => /%u different symbols %
 passo max % =>  max step %
 cicli\n =>  cycles\n
 fermato % =>  stopped %
frame % => frames %
 passi % =>  steps %
 cicli TS %.0f bit/s  =>  cycles TS %.0f bit/s 
pacchetti nulli % => null packets %
campo => field
pacchetti => packets
parita' => parity
fase %-10s passi %7 => phase %-10s steps %7
 cicli  totale %8 =>  cycles  total %8
 kcicli\n =>  kcycles\n
 simboli SR % =>  symbols SR %
ERR syminfo: partizione symbols assente o senza intestazione PDXSYM01\n => ERR syminfo: symbols partition missing or without the PDXSYM01 header\n
ERR simboli assenti\n => ERR no symbols\n
 cicli ritardo scambio max % =>  cycles max swap delay %
  ctrl finale %08 =>   final ctrl %08
TX PP %u MHz mode %u ms %u periodo %u us alloc %u\n => TX PP %u MHz mode %u ms %u period %u us alloc %u\n
 ctrl in corsa %08 =>  ctrl running %08
 fine %08 =>  end %08
 scambi % =>  swaps %
ripristinato %08 => restored %08
OK owntest letto_col_motore %08 => OK owntest read_with_engine %08
 dopo_scrittura %08 =>  after_write %08
 dopo_rilascio %08 =>  after_release %08
 (22222222 = scrittura arrivata, 11111111 = persa)\n =>  (22222222 = write arrived, 11111111 = lost)\n
ctrl prima %08 => ctrl before %08
 in corsa %08 =>  running %08
 dopo %08 =>  after %08
TX DACP %u MHz reg 0x%08x val 0x%08x amp %d tono %d kHz ms %u\n => TX DACP %u MHz reg 0x%08x val 0x%08x amp %d tone %d kHz ms %u\n
owner prima %08 => owner before %08
 ctrl prima %08 =>  ctrl before %08
 campioni % =>  samples %
OK cw %s amp %d manipolazione %s\n => OK cw %s amp %d keying %s\n
IN CORSO => RUNNING
fermo => stopped
ERR solo durante la CW\n => ERR only while CW is running\n
ERR cw gia' in corso (CW OFF)\n => ERR cw already running (CW OFF)\n
ERR GPIO STOP a massa\n => ERR GPIO STOP to ground\n
ERR uso: CW ON <13|6> [amp] [s]  |  CW MORSE <13|6> <wpm> <pausa_s> <portante_s> <testo>\n => ERR usage: CW ON <13|6> [amp] [s]  |  CW MORSE <13|6> <wpm> <pause_s> <carrier_s> <text>\n
ERR comando\n => ERR command\n
'''
PAIRS = dict(l.split(" => ", 1) for l in TABLE.split("\n") if l)
TOKEN = re.compile(r'//[^\n]*|/\*.*?\*/|"(?:\\.|[^"\\\n])*"|\'(?:\\.|[^\'\\\n])*\'', re.S)      # comments, strings, characters

def translate(text):
    """Returns (C source with English strings, number of strings changed)."""
    n = 0
    def one(m):
        nonlocal n
        s = m.group(0)
        if s[0] != '"': return s
        t = s[1:-1]; e = PAIRS.get(t)
        if e is None and t.startswith("ERR uso: "): e = "ERR usage: " + t[9:].replace(" valore\\n", " value\\n")
        if e is None: return s
        n += 1; return '"' + e + '"'
    return TOKEN.sub(one, text), n
