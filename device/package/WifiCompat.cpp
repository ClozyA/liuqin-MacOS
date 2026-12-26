// SPDX-License-Identifier: BSD-2-Clause-Patent
// Board glue between the liuqin Wi-Fi driver and the native Apple80211/ShengEthernet package.
#include <stdint.h>

extern "C" void sheng_ethernet_probe(void) __attribute__((weak_import));
extern "C" void liuqin_identity_ethernet_start(void) {
    if (sheng_ethernet_probe) sheng_ethernet_probe();
}

// The old WCN6855 runtime has no platform-sleep MHI M3 path and no AWDL
// interface; keep the optional weak hooks linkable and harmless.
extern "C" int nw_wifi_m3_request(int) { return -45; }
extern "C" int nw_wifi_m3_state(void) { return 0; }
extern "C" void sheng_wifi_awdl_radio_power(int) {}
extern "C" volatile uint32_t sheng_power_mode = 0;
extern "C" volatile uint32_t sheng_pm_settings_mask = 0;
extern "C" int boot_kthread_report(const char *, char *, unsigned) { return -1; }
extern "C" unsigned boot_cpu_kick(char *, unsigned) { return 0; }
