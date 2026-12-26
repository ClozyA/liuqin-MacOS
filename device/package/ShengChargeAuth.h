/* SPDX-License-Identifier: BSD-2-Clause-Patent */
#ifndef SHENG_CHARGE_AUTH_H
#define SHENG_CHARGE_AUTH_H
#include <stdint.h>

/* Xiaomi MiPPS/UVDM charging authentication over PMIC GLINK owner 32778.
 * Property numbers follow the SM8475 liuqin qcom_battmgr XM ABI (see xiaomi
 * mainline qcom_battmgr.c: XM_ADAPTER_SVID=18, XM_ADAPTER_ID=17, XM_PD_VERIFIED=19,
 * XM_PDO2=20, XM_FASTCHG_MODE=38, XM_REAL_TYPE=6, XM_CURRENT_STATE=16,
 * XM_SLAVE_AUTHENTIC=139). The firmware owns PD/PPS contracts, charge pumps,
 * current limits and thermal regulation; this state machine only authenticates
 * the fuel gauges and adapter and writes the verified verdict. */
#define SHENG_CHARGE_REQUEST_BYTES 52u
enum {
    ChargeIdle, ChargeGaugeCheck, ChargeGaugeChallenge, ChargeGaugeDigest, ChargeGaugeMark,
    ChargeCheckPdVerified, ChargeCheckFastchg,
    ChargeAdapterCheck, ChargeHostRole, ChargeVdmWrite, ChargeVdmState, ChargeVdmDigest,
    ChargeAdapterId, ChargeRemoveCompensation, ChargeVerified, ChargePdMark,
    ChargeDiagnostics, ChargeDone, ChargeFailed
};
enum {
    ChargeAdapterSvid, ChargePdo2, ChargeAdapterIdValue, ChargeApdoMax, ChargePowerMax,
    ChargeFastMode, ChargeQuickType, ChargeRealType, ChargeCurrentState, ChargePdVerified,
    ChargePump1Current, ChargePump2Current, ChargePumpVoltage, ChargeConnectorTemp,
    ChargeVdmVersion, ChargeVdmVoltage, ChargeVdmTemperature, ChargeThermalTemp,
    ChargeDiagnosticCount
};
typedef struct {
    void (*random)(void *, uint32_t);
    void (*hmac)(const uint8_t *, uint32_t, const uint8_t *, uint32_t, uint8_t[32]);
} ShengChargeCrypto;
typedef struct {
    ShengChargeCrypto crypto;
    uint32_t state, pending, opcode, property, pending_bytes;
    uint64_t due_ms, deadline_ms;
    uint32_t generation, reads, writes, errors, timeouts, ignored, retries;
    uint32_t gauge_verified, adapter_verified, diagnostic_valid;
    int32_t diagnostic[ChargeDiagnosticCount];
    int32_t result, last_result, host_ready;
    uint8_t online, enabled, slave, tries, seed_index, vdm_command, diagnostic_cursor, diagnostic_due, cancelled;
    uint8_t mipps_attempts, id_tries, fg1_failed, soft_pps;
    uint64_t fg1_late_due_ms;
    uint8_t challenge[32], expected[32];
    /* Last fuel-gauge digest exchange, for telemetry diagnostics. */
    uint32_t dbg_bytes, dbg_prop;
    uint8_t dbg_challenge[32], dbg_got[32], dbg_calc[32];
    uint8_t dbg_calc1[32];
    uint8_t dbg_raw[52];
    uint32_t dbg_slave;
} ShengChargeAuth;

void sheng_charge_auth_init(ShengChargeAuth *, const ShengChargeCrypto *);
void sheng_charge_auth_reconnect(ShengChargeAuth *, uint64_t now_ms);
void sheng_charge_auth_observe(ShengChargeAuth *, int online, int usb_type, uint64_t now_ms);
uint32_t sheng_charge_auth_next(ShengChargeAuth *, uint64_t now_ms, uint8_t out[SHENG_CHARGE_REQUEST_BYTES]);
int sheng_charge_auth_receive(ShengChargeAuth *, const uint8_t *, uint32_t, uint64_t now_ms);
void sheng_charge_auth_timeout(ShengChargeAuth *, uint64_t now_ms);
uint32_t sheng_charge_auth_wait_ms(const ShengChargeAuth *, uint64_t now_ms);

#endif
