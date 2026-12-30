/* USB transport-stream input for the PDX C5 beacon - GPL-3.0
 * Command "USB <13|6> <kHz> <sr> <amp> <call> [ant 0|1]" -> request saved in NVS -> reboot into LAB (clean radio) ->
 * pdx_usb_run_if_pending() -> TX with the TS taken from USB. During TX the engine masks interrupts, so the USB
 * hardware FIFO is polled from the engine's stream loop (pdx_usb_poll, one call per ~300 us interval).
 * Ends (host silent 3 s, or 20 s before any data) -> back to CONFIG, never into the beacon cycle. */
#include <ctype.h>
#include <inttypes.h>
#include <math.h>
#include <stdarg.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include "nvs.h"
#include "nvs_flash.h"
#include "esp_timer.h"
#include "esp_system.h"
#include "esp_heap_caps.h"
#include "freertos/FreeRTOS.h"
#include "freertos/task.h"
#include "driver/usb_serial_jtag.h"
#include "driver/usb_serial_jtag_vfs.h"
#include "hal/usb_serial_jtag_ll.h"
#include "soc/soc.h"
#include "soc/usb_serial_jtag_reg.h"
#include "esp_rom_sys.h"
#include "driver/gpio.h"
#include "soc/interrupts.h"
#include "beacon.h"
#include "rf_c5.h"
#include "led_status.h"

#define MAGIC 0x55534231u
#define RING_MAX 2048u                       /* the ring lives in the low-power RAM: what the engine leaves free (see pdx_usb_run_if_pending) */
#define RING_MIN 512u
#define ENGINE_LP_BYTES (6144u + 8100u)      /* rf_c5.c takes live_bch + live_cw1 from the same RAM when the TX starts */
typedef struct { uint32_t magic, band, khz, sr; int32_t amp; char call[16]; int32_t ant; } req_t;   /* ant: -1 as configured, 0 PCB ceramic, 1 IPEX */
static req_t req;
static uint8_t *ring;
static volatile uint32_t rd, wr;
static volatile bool active, got_data;
static volatile int64_t last_rx;
static pdx_bcn_cfg_t cfg;
static int band;

static bool req_save(void)
{
    nvs_handle_t h;
    if (nvs_open("usbreq", NVS_READWRITE, &h) != ESP_OK) return false;
    esp_err_t e = nvs_set_blob(h, "req", &req, sizeof req);
    if (e == ESP_OK) e = nvs_commit(h);
    nvs_close(h);
    return e == ESP_OK;
}

static bool req_take(void)             /* read and erase, so a later LAB boot never re-runs it */
{
    nvs_handle_t h; size_t n = sizeof req; bool ok = false;
    if (nvs_open("usbreq", NVS_READWRITE, &h) != ESP_OK) return false;
    if (nvs_get_blob(h, "req", &req, &n) == ESP_OK && n == sizeof req && req.magic == MAGIC) ok = true;
    nvs_erase_all(h); nvs_commit(h); nvs_close(h);
    return ok;
}

static void rep_clear(void);

void pdx_usb_request(const char *p)
{
    unsigned b, khz, sr; int amp; char call[16] = {0}; int ant = -1;
    const int nf = sscanf(p, "%*s %u %u %u %d %15s %d", &b, &khz, &sr, &amp, call, &ant);
    if (nf != 5 && nf != 6) { printf("ERR usage: USB <13|6> <kHz> <sr> <amp> <call> [ant: 0 PCB, 1 IPEX]\n"); return; }
    bool ok = (b == 13 && khz >= 2300000 && khz <= 2450000) || (b == 6 && khz >= 5650000 && khz <= 5850000);
    ok = ok && (sr == 125000 || sr == 250000 || sr == 333000) && amp >= 1 && amp <= 300 && call[0];
    if (nf == 6 && ant != 0 && ant != 1) ok = false;
    for (const char *c = call; *c; c++) if (!isalnum((unsigned char)*c) && *c != '/') ok = false;
    if (!ok) { printf("ERR USB parameters\n"); return; }
    memset(&req, 0, sizeof req);
    req.magic = MAGIC; req.band = (b == 13) ? 0 : 1; req.khz = khz; req.sr = sr; req.amp = amp;
    req.ant = (nf == 6) ? ant : -1;
    strcpy(req.call, call);
    rep_clear();
    if (!req_save()) { printf("ERR USB nvs\n"); return; }
    printf("OK USB restarting\n"); fflush(stdout);
    vTaskDelay(pdMS_TO_TICKS(100));
    pdx_bcn_reboot(PDX_BCN_BOOT_LAB, (int)req.band, 1);
}

/* The radio engine hands RAM banks 1 and 2 to the DAC in turn while it transmits, and bank 0 is full: anything the polling code touches
 * would be unreadable half of the time. So this block and the ring live in the low-power RAM, which the CPU can always reach. */
typedef struct {
    uint32_t rm;                                           /* ring size - 1 */
    uint32_t n_under, n_nosync, n_pass, n_null, fill_max, n_poll, n_polldata, bytes_in, discarded, n_full, n_short;
    uint32_t seq_n, seq_last, seq_gap, seq_dup, not_num; bool seq_have;     /* feed.py numbered null packets */
    uint32_t pbytes, pframes, pdup, dh[6];                 /* frames: accepted, repeated copies, jumps of the frame number */
    uint8_t fr_last; bool fr_have;
    int64_t now;                                           /* coarse clock, refreshed every 256 polls: the hot path must not read the system timer */
    uint32_t lp_free0, lp_free1, ring_addr, dg_addr;
    int64_t t0, tp0, tp1, tq0, tq1;
} diag_t;
static diag_t *dg;

/* the report is printed AND kept in flash (namespace "usbrep"), so it survives the host losing the port: ask with USBREP */
static char *rbuf; static size_t rlen;
static void rp(const char *f, ...)
{
    char line[220]; va_list a; va_start(a, f); vsnprintf(line, sizeof line, f, a); va_end(a);
    fputs(line, stdout);
    const size_t k = strlen(line);
    if (rbuf && rlen + k < 2000) { memcpy(rbuf + rlen, line, k + 1); rlen += k; }
}
static void rep_clear(void)
{
    nvs_handle_t h; if (nvs_open("usbrep", NVS_READWRITE, &h) != ESP_OK) return;
    nvs_erase_all(h); nvs_commit(h); nvs_close(h);
}
static void rep_save(void)
{
    if (!rbuf || !rlen) return;
    nvs_handle_t h; size_t n = 0; if (nvs_open("usbrep", NVS_READWRITE, &h) != ESP_OK) return;
    const char *key = (nvs_get_blob(h, "r1", NULL, &n) == ESP_OK) ? "r2" : "r1";      /* first segment and latest segment */
    nvs_set_blob(h, key, rbuf, rlen + 1); nvs_commit(h); nvs_close(h);
}
void pdx_usb_report(void)
{
    nvs_handle_t h; bool any = false;
    printf("USB REP last restart: reason %d (3=software 4=PANIC 5/6/7=watchdog 1=power-on)\n", (int)esp_reset_reason());
    if (nvs_open("usbrep", NVS_READWRITE, &h) == ESP_OK) {
        static const char *keys[2] = {"r1", "r2"};
        for (int i = 0; i < 2; i++) {
            size_t n = 0;
            if (nvs_get_blob(h, keys[i], NULL, &n) != ESP_OK || !n) continue;
            char *t = malloc(n + 1);
            if (t && nvs_get_blob(h, keys[i], t, &n) == ESP_OK) { t[n] = 0; printf("USB REP %s:\n%s", keys[i], t); any = true; }
            free(t);
        }
        nvs_erase_all(h); nvs_commit(h); nvs_close(h);
    }
    printf(any ? "USB REP END\n" : "USB REP empty\n");
}

/* called by pdx_mux_next(): next TS packet from the ring, or a null packet on underrun.
 * The producer asks for one packet per step (~every 3 ms), so a small ring is enough. Block copies only: ~10k cycles per step. */
static bool pass_inner(uint8_t *pkt)
{
    const uint32_t rm = dg->rm, rs = rm + 1u;
    uint32_t r = rd;
    const uint32_t w = wr;
    dg->n_pass++;
    if (!dg->tp0) { dg->tp0 = dg->now; }
    dg->tp1 = dg->now;
    int scan = 0;
    while (w - r >= 188) {
        if (++scan > 300) break;                                                        /* never burn the engine's budget on a long resync */
        const uint32_t i = r & rm;
        if (ring[i] == 0x47 && (w - r < 189 || ring[(r + 188) & rm] == 0x47)) {   /* two syncs = aligned */
            if (i + 188 <= rs) memcpy(pkt, ring + i, 188);
            else { const uint32_t k = rs - i; memcpy(pkt, ring + i, k); memcpy(pkt + k, ring, 188 - k); }
            rd = r + 188;
            if (pkt[1] == 0x1F && pkt[2] == 0xFF && pkt[8] == 0xA5) {          /* feed.py test stream: numbered nulls */
                const uint32_t sq = ((uint32_t)pkt[4] << 24) | ((uint32_t)pkt[5] << 16) | ((uint32_t)pkt[6] << 8) | pkt[7];
                if (dg->seq_have) { if (sq > dg->seq_last + 1) dg->seq_gap += sq - dg->seq_last - 1; else if (sq <= dg->seq_last) dg->seq_dup++; }
                dg->seq_have = true; dg->seq_last = sq; dg->seq_n++;
            } else dg->not_num++;
            return true;
        }
        r++; dg->discarded++;                                                           /* resync */
    }
    rd = r;
    dg->n_null++; if (w - r < 188) dg->n_under++; else dg->n_nosync++;
    pkt[0] = 0x47; pkt[1] = 0x1F; pkt[2] = 0xFF; pkt[3] = 0x10;
    memset(pkt + 4, 0xFF, 184);
    return true;
}

bool pdx_usb_pass(uint8_t *pkt)
{
    if (!active) return false;
    return pass_inner(pkt);
}

/* Reads the USB FIFO by polling (interrupts are masked in the engine anyway). Host framing (host/frame.py): every 64-byte USB packet =
 * 1 sequence byte + 63 TS bytes (a repeated number is a duplicate copy and is dropped). Flow control: when the ring has no room the packet
 * stays in the chip's FIFO, the chip answers NAK and Windows simply waits - nothing is lost. */
static void rx_drain(int maxk)
{
    uint8_t buf[64];
    const uint32_t rm = dg->rm, rs = rm + 1u;
    for (int k = 0; k < maxk; k++) {
        if (rs - (wr - rd) < 64u) { dg->n_full++; break; }
        if (!usb_serial_jtag_ll_rxfifo_data_available()) break;
        for (int i = 0; i < 64; i++) buf[i] = (uint8_t)REG_READ(USB_SERIAL_JTAG_EP1_REG);   /* data register only: the helper also reads the status flag for every byte */
        dg->n_polldata++; dg->bytes_in += 64;
        last_rx = dg->now; got_data = true;
        if (!dg->tq0) { dg->tq0 = dg->now; }
        dg->tq1 = dg->now;
        if (dg->fr_have && buf[0] == dg->fr_last) { dg->pdup++; continue; }          /* repeat copy */
        if (dg->fr_have) { const uint8_t d = (uint8_t)(buf[0] - dg->fr_last); dg->dh[d == 1 ? 0 : d == 2 ? 1 : d == 3 ? 2 : d == 4 ? 3 : d <= 8 ? 4 : 5]++; }
        dg->fr_have = true; dg->fr_last = buf[0]; dg->pframes++; dg->pbytes += 63;
        uint32_t w = wr;
        for (int i = 1; i < 64; i++) ring[w++ & rm] = buf[i];
        __sync_synchronize();
        wr = w;
        if (w - rd > dg->fill_max) dg->fill_max = w - rd;
    }
}

/* the engine calls this every interval pair */
void pdx_usb_poll(void)
{
    if (!active) return;
    if ((++dg->n_poll & 255u) == 0) dg->now = esp_timer_get_time();
    rx_drain(3);
}

/* called by the engine's frame builder before it asks for a TS packet. It builds a frame's data field in a burst (about 33 packets in a row),
 * faster than the chip's FIFO can refill the small ring: instead of padding with null packets (which wastes channel capacity), it waits for
 * the data and tries again at its next step. Before the first data arrives, and when the host has gone quiet, it never waits. */
bool pdx_usb_ready(void)
{
    if (!active || !got_data) return true;
    if (wr - rd >= 188u) return true;
    return dg->now - last_rx > 300000;
}

bool pdx_usb_want_stop(void)                  /* host silent: 3 s after data, 20 s before any */
{
    return active && (esp_timer_get_time() - last_rx > (got_data ? 3000000 : 20000000));
}

/* like pdx_bcn_segment(), but it always ends in CONFIG so the stock beacon cycle can never start */
static void usb_segment(const pdx_bcn_cfg_t *c, int b)
{
    pdx_bcn_quick_clear();
    const uint32_t fk = b == 0 ? c->f13_khz : c->f6_khz;
    const double lvl = 20.0 * log10((double)c->amp / 480.0);
    char prov[40], ftxt[16];
    snprintf(prov, sizeof prov, "BEACON %" PRIu32 ".%03" PRIu32 " MHz", fk / 1000u, fk % 1000u);
    snprintf(ftxt, sizeof ftxt, "%" PRIu32 ".%03" PRIu32 " MHz", fk / 1000u, fk % 1000u);
    pdx_rf_live_source(b == 0 ? 1 : 0, c->call, prov);
    pdx_rf_live_overlay(c->call, ftxt);
    pdx_rf_set_ppm(c->ppm_x100);
    if (!pdx_rf_tune_khz(fk)) { printf("USB ERR frequency\n"); fflush(stdout); pdx_bcn_reboot(PDX_BCN_BOOT_CONFIG, b, 1); }
    printf("USB TX %s %" PRIu32 ".%03" PRIu32 " MHz SR %" PRIu32 " amp %d\n", b == 0 ? "13cm" : "6cm",
           fk / 1000u, fk % 1000u, c->sr, (int)c->amp);
    fflush(stdout);
    vTaskDelay(pdMS_TO_TICKS(50));
    {   /* aerial switch (GPIO26): the pin is set up here too, so it does not depend on what app_main did before */
        const gpio_config_t ag = {.pin_bit_mask = 1ULL << PDX_C5_ANT_GPIO, .mode = GPIO_MODE_INPUT_OUTPUT};
        gpio_config(&ag);
    }
    pdx_bcn_route(c, b, true);
    printf("USB antenna: %s (GPIO%d = %d)\n", (b == 0 ? c->ant13 : c->ant6) ? "IPEX connector" : "onboard PCB/ceramic",
           (int)PDX_C5_ANT_GPIO, gpio_get_level(PDX_C5_ANT_GPIO));
    if (b == 0) pdx_led_tx(lvl); else pdx_led_tx6(lvl);
    /* remove the stock driver console falls back to plain FIFO writes; the engine polls the FIFO */
    fflush(stdout); vTaskDelay(pdMS_TO_TICKS(20));
    usb_serial_jtag_vfs_use_nonblocking();
    usb_serial_jtag_driver_uninstall();
    usb_serial_jtag_ll_disable_intr_mask(0xFFFFFFFFu);
    usb_serial_jtag_ll_clr_intsts_mask(0xFFFFFFFFu);
    pdx_stream_res_t r;
    const char *e = pdx_rf_s2live(c->sr, c->amp, 0x7FFFFFFFu, 50, 0, 0, &r);   /* the engine caps the duration */
    usb_serial_jtag_ll_disable_intr_mask(0xFFFFFFFFu);
    pdx_led_idle();
    pdx_bcn_route(c, b, false);
    rp("USB result: error %s, stopped by pin/host %d, host silent %d, duration %" PRIu32 " ms\n", e ? e : "-", e ? -1 : (int)r.stopped, (int)pdx_usb_want_stop(),
       (uint32_t)((esp_timer_get_time() - dg->t0) / 1000));
    if (e) rp("USB ERR %s\n", e);
    else {
        pdx_live_stats_t st;
        pdx_rf_live_stats(&st);
        rp("USB end of TX: frames %" PRIu32 " DUMMY %" PRIu32 " max delay %" PRIu32 " overruns %" PRIu32 " stopped %" PRIu32 "\n",
               st.frames, st.dummies, r.late_max, r.overruns, r.stopped);
        rp("USB packets %" PRIu32 " null %" PRIu32 " (ring short %" PRIu32 ", sync not found %" PRIu32 ") ring max %" PRIu32 "/%" PRIu32 " B | input %" PRIu32 " B, poll %" PRIu32 " (with data %" PRIu32 "), ring full %" PRIu32 " times, not 64 B %" PRIu32 "\n",
               dg->n_pass, dg->n_null, dg->n_under, dg->n_nosync, dg->fill_max, dg->rm + 1u, dg->bytes_in, dg->n_poll, dg->n_polldata, dg->n_full, dg->n_short);
        rp("USB memory (low-power RAM): free before %" PRIu32 " B, after %" PRIu32 " B | dg %08" PRIx32 " ring %08" PRIx32 "\n", dg->lp_free0, dg->lp_free1, dg->dg_addr, dg->ring_addr);
        rp("USB frames: received %" PRIu32 " (%" PRIu32 " B useful), repeat copies %" PRIu32 " | number jumps 1:%" PRIu32 " 2:%" PRIu32 " 3:%" PRIu32 " 4:%" PRIu32 " 5-8:%" PRIu32 " 9+:%" PRIu32 "\n",
               dg->pframes, dg->pbytes, dg->pdup, dg->dh[0], dg->dh[1], dg->dh[2], dg->dh[3], dg->dh[4], dg->dh[5]);
        rp("USB numbered test: TS packets %" PRIu32 " last %" PRIu32 " missing %" PRIu32 " repeated %" PRIu32 " unnumbered %" PRIu32 " | dropped %" PRIu32 " B\n",
               dg->seq_n, dg->seq_last, dg->seq_gap, dg->seq_dup, dg->not_num, dg->discarded);
        rp("USB times, ms from start (80 ms clock): pass %" PRIu32 "..%" PRIu32 ", data %" PRIu32 "..%" PRIu32 "\n",
               (uint32_t)((dg->tp0 - dg->t0) / 1000), (uint32_t)((dg->tp1 - dg->t0) / 1000), (uint32_t)((dg->tq0 - dg->t0) / 1000), (uint32_t)((dg->tq1 - dg->t0) / 1000));
    }
    rep_save();
    fflush(stdout);
    vTaskDelay(pdMS_TO_TICKS(50));
    /* the engine caps one TX at ~2 min: if the host is still streaming, carry on with a fresh segment */
    if (!e && !r.stopped && !pdx_usb_want_stop() && req_save()) pdx_bcn_reboot(PDX_BCN_BOOT_LAB, b, 1);
    pdx_bcn_reboot(PDX_BCN_BOOT_CONFIG, b, 1);
}

void pdx_usb_run_if_pending(const pdx_bcn_cfg_t *c)
{
    if (!req_take()) return;
    cfg = *c; band = (int)req.band;
    strncpy(cfg.call, req.call, sizeof cfg.call - 1); cfg.call[sizeof cfg.call - 1] = 0;
    if (band == 0) cfg.f13_khz = req.khz; else cfg.f6_khz = req.khz;
    cfg.sr = req.sr; cfg.amp = req.amp; cfg.bands = (uint8_t)(1u << band);
    if (req.ant == 0 || req.ant == 1) {                      /* aerial chosen in the panel; otherwise the board's own setting stays */
        if (band == 0) { cfg.ant13 = (uint8_t)req.ant; } else { cfg.ant6 = (uint8_t)req.ant; }
    }
    dg = heap_caps_calloc(1, sizeof *dg, MALLOC_CAP_RTCRAM);
    if (dg) {
        dg->lp_free0 = (uint32_t)heap_caps_get_free_size(MALLOC_CAP_RTCRAM);
        const uint32_t avail = dg->lp_free0 > ENGINE_LP_BYTES + 192u ? dg->lp_free0 - ENGINE_LP_BYTES - 192u : 0u;   /* what the engine leaves */
        uint32_t rs = RING_MAX; while (rs > RING_MIN && rs + 16u > avail) rs >>= 1;
        if (rs + 16u <= avail) ring = heap_caps_malloc(rs, MALLOC_CAP_RTCRAM);
        if (ring) dg->rm = rs - 1u;
        dg->lp_free1 = (uint32_t)heap_caps_get_free_size(MALLOC_CAP_RTCRAM);
        dg->dg_addr = (uint32_t)(uintptr_t)dg; dg->ring_addr = (uint32_t)(uintptr_t)ring;
    }
    rbuf = calloc(1, 2048); rlen = 0;
    if (!ring || !dg) { printf("ERR USB: not enough low-power RAM (%u B free)\n", dg ? (unsigned)dg->lp_free0 : 0u); fflush(stdout); pdx_bcn_reboot(PDX_BCN_BOOT_CONFIG, band, 1); }
    dg->t0 = dg->now = esp_timer_get_time();
    rd = wr = 0; got_data = false; last_rx = esp_timer_get_time(); active = true;
    printf("USB READY\n"); fflush(stdout);
    usb_segment(&cfg, band);                  /* never returns */
}
