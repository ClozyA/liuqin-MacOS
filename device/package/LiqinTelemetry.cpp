// SPDX-License-Identifier: BSD-2-Clause-Patent
// Read-only IOKit telemetry for ErhaiStatus's device profile: CPU cluster frequencies, GPU clock and busy share,
// TSENS temperatures, battery temperature, refresh rate and brightness. Publishes properties on LiqinTelemetry and
// refreshes them once a second.
#include <IOKit/IOService.h>
#include <IOKit/IOPlatformExpert.h>
#include <IOKit/IOLib.h>
#include <kern/thread.h>
#include <libkern/OSKextLib.h>
#include <libkern/c++/OSNumber.h>
#include <mach/kmod.h>
#include <pexpert/pexpert.h>

extern kmod_info_t g_kernel_kmod_info;
extern "C" void liqin_telemetry_static_init(void) __asm__("__GLOBAL__sub_I_LiqinTelemetry.cpp");
extern "C" {
extern volatile uint32_t native_cpufreq_live_mhz[3], native_cpufreq_max_mhz[3];   // D0 A510, D1 A710, D2 X2
extern volatile uint32_t native_liuqin_gpu_stats[8];
extern volatile uint32_t native_gpu_dcvs[15];
extern volatile int32_t native_thermal_now[8];
extern volatile int32_t native_battery_stats[16];
extern volatile int32_t native_charger_stats[16] __attribute__((weak_import));
extern volatile int32_t native_charger_auth_stats[32] __attribute__((weak_import));
extern volatile int32_t native_charger_auth_dbg[64] __attribute__((weak_import));
extern volatile int32_t native_backlight_stats[16];
}

class LiqinTelemetry : public IOService {
    OSDeclareDefaultStructors(LiqinTelemetry)
    static void loop(void *self, wait_result_t) {
        for (;;) {
            IOSleep(1000);
            static_cast<LiqinTelemetry *>(self)->update();
        }
    }
    void num(const char *key, uint32_t value) {
        OSNumber *n = OSNumber::withNumber((unsigned long long)value, 32);
        if (n) {setProperty(key, n); n->release();}
    }
    void update() {
        // ErhaiStatus orders clusters fastest first: cluster 0 = Cortex-X2 (D2), 1 = A710 (D1), 2 = A510 (D0).
        static const unsigned map[3] = {2, 1, 0};
        static const char *const curKeys[3] = {"cpu0-current-khz", "cpu1-current-khz", "cpu2-current-khz"};
        static const char *const maxKeys[3] = {"cpu0-max-khz", "cpu1-max-khz", "cpu2-max-khz"};
        for (unsigned i = 0; i < 3; ++i) {
            num(curKeys[i], native_cpufreq_live_mhz[map[i]] * 1000u);
            num(maxKeys[i], native_cpufreq_max_mhz[map[i]] * 1000u);
        }
        int32_t cpuTemp = native_thermal_now[0];
        for (unsigned d = 1; d < 3; ++d) if (native_thermal_now[d] > cpuTemp) cpuTemp = native_thermal_now[d];
        num("cpu-temp-c", cpuTemp > 0 ? (uint32_t)((cpuTemp + 500) / 1000) : 0u);
        num("gpu-temp-c", native_thermal_now[4] > 0 ? (uint32_t)((native_thermal_now[4] + 500) / 1000) : 0u);
        num("skin-temp-c", native_battery_stats[4] > 0 ? (uint32_t)((native_battery_stats[4] + 50) / 100) : 0u);
        num("gpu-current-mhz", native_liuqin_gpu_stats[4]);
        num("gpu-max-mhz", 900u);
        num("gpu-busy-pct", native_gpu_dcvs[4]);
        unsigned hz = 0;
        if (!PE_parse_boot_argn("vsync", &hz, sizeof hz) || !hz) hz = 60;
        num("refresh-hz", hz);
        const int32_t level = native_backlight_stats[2];
        const int32_t pct = level <= 100 ? 0 : (level >= 2047 ? 100 : (level - 100) * 100 / (2047 - 100));
        num("brightness-pct", (uint32_t)(pct < 0 ? 0 : pct));
        num("gpu-irq", 1u);
        // Charger / MiPPS authentication diagnostics (read-only; see ShengBattery.cpp / ShengChargeAuth.c).
        if (&native_charger_stats != nullptr) {
            static const char *const ckeys[16] = {
                "charger-online", "charger-usb-type", "charger-adapter-type", "charger-real-type",
                "charger-input-limit-ma", "charger-max-ma", "charger-usb-mv", "charger-usb-ma",
                "charger-batt-status", "charger-charge-type", "charger-thermal-level",
                "charger-charge-current-ma", "charger-power-max-w", "charger-flags",
                "charger-limit-sets", "charger-limit-result"};
            for (unsigned i = 0; i < 16; ++i) num(ckeys[i], (uint32_t)native_charger_stats[i]);
        }
        if (&native_charger_auth_stats != nullptr) {
            static const char *const akeys[14] = {
                "charger-auth-state", "charger-auth-generation", "charger-auth-result",
                "charger-auth-last-result", "charger-auth-gauge-verified",
                "charger-auth-adapter-verified", "charger-auth-pending", "charger-auth-reads",
                "charger-auth-writes", "charger-auth-errors", "charger-auth-timeouts",
                "charger-auth-retries", "charger-auth-host-ready", "charger-auth-diag-valid"};
            for (unsigned i = 0; i < 14; ++i) num(akeys[i], (uint32_t)native_charger_auth_stats[i]);
            static const char *const dkeys[18] = {
                "charger-diag-svid", "charger-diag-pdo2", "charger-diag-adapter-id", "charger-diag-apdo-max",
                "charger-diag-power-max", "charger-diag-fast-mode", "charger-diag-quick-type",
                "charger-diag-real-type", "charger-diag-current-state", "charger-diag-pd-verified",
                "charger-diag-pump1-current", "charger-diag-pump2-current", "charger-diag-pump-voltage",
                "charger-diag-connector-temp", "charger-diag-vdm-version", "charger-diag-vdm-voltage",
                "charger-diag-vdm-temperature", "charger-diag-thermal-temp"};
            for (unsigned i = 0; i < 18; ++i) num(dkeys[i], (uint32_t)native_charger_auth_stats[14 + i]);
        }
        if (&native_charger_auth_dbg != nullptr) {
            num("charger-dbg-bytes", (uint32_t)native_charger_auth_dbg[0]);
            num("charger-dbg-prop", (uint32_t)native_charger_auth_dbg[1]);
            static const char *const parts[4] = {"chal", "got", "calc", "calc1"};
            char key[48];
            for (unsigned p = 0; p < 4; ++p) {
                for (unsigned w = 0; w < 8; ++w) {
                    snprintf(key, sizeof key, "charger-dbg-%s%u", parts[p], w);
                    num(key, (uint32_t)native_charger_auth_dbg[2 + p * 8 + w]);
                }
            }
            for (unsigned w = 0; w < 13; ++w) {
                snprintf(key, sizeof key, "charger-raw%u", w);
                num(key, (uint32_t)native_charger_auth_dbg[34 + w]);
            }
            num("charger-dbg-slave", (uint32_t)native_charger_auth_dbg[47]);
        }
    }
public:
    bool start(IOService *provider) override {
        if (!IOService::start(provider)) return false;
        update();
        registerService();
        thread_t t = nullptr;
        if (kernel_thread_start(loop, this, &t) == KERN_SUCCESS) thread_deallocate(t);
        return true;
    }
};
OSDefineMetaClassAndStructors(LiqinTelemetry, IOService)

extern "C" void liqin_telemetry_probe(void) {
    static bool attempted;
    if (attempted) return;
    attempted = true;
    void *handle = OSMetaClass::preModLoad(g_kernel_kmod_info.name);
    if (!handle) return;
    liqin_telemetry_static_init();
    if (OSMetaClass::postModLoad(handle)) return;
    LiqinTelemetry *svc = OSTypeAlloc(LiqinTelemetry);
    if (svc && svc->init() && svc->attach(IOService::getPlatform()) && svc->start(IOService::getPlatform())) return;
    if (svc) {svc->detach(IOService::getPlatform()); svc->release();}
}
