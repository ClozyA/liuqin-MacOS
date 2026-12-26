import shlex, shutil, subprocess, tarfile
from pathlib import Path
base = Path(__file__).resolve().parents[1] / 'migration/build'
ATH_WIFI = base / 'Ath12kWifi19'
OUT = base / 'mac001-wcn'
sdk = subprocess.check_output(['xcrun','--sdk','macosx','--show-sdk-path'],text=True).strip()
CLANG = 'clang -target arm64e-apple-macos27.0 -isysroot ' + shlex.quote(sdk)
def run(cmd, **kwargs):
    subprocess.run(cmd, check=True, **kwargs)

def build_wifi():
    wpa_tar = base / 'wpa_supplicant-2.12.tar.gz'
    assert wpa_tar.is_file(), f'Missing {wpa_tar}'
    wpa_src = OUT / 'wpa-src'
    wpa_obj = OUT / 'wpa-macos27'
    wpa_src.mkdir(parents=True, exist_ok=True)
    wpa_obj.mkdir(parents=True, exist_ok=True)
    staged_wpa: dict[str, bytes] = {}
    with tarfile.open(wpa_tar) as arc:
        for m in arc.getmembers():
            rel = Path(m.name).relative_to('wpa_supplicant-2.12')
            dst = wpa_src / rel
            if m.isdir():
                dst.mkdir(parents=True, exist_ok=True)
            elif m.isfile():
                dst.parent.mkdir(parents=True, exist_ok=True)
                staged_wpa[str(rel)] = arc.extractfile(m).read()

    def wpa_replace(rel: str, old: str, new: str) -> None:
        txt = staged_wpa[rel].decode()
        assert txt.count(old) == 1, f'wpa_supplicant patch anchor mismatch in {rel}'
        staged_wpa[rel] = txt.replace(old, new).encode()

    wpa_replace('src/drivers/drivers.mak', '##### COMMON DRIVERS\n', """##### COMMON DRIVERS

ifdef CONFIG_DRIVER_SHENG
DRV_CFLAGS += -DCONFIG_DRIVER_SHENG
DRV_OBJS += ../src/drivers/driver_sheng.o
DRV_OBJS += ../src/drivers/nw_control_client.o
DRV_OBJS += ../src/drivers/nw_control_wire.o
DRV_OBJS += ../src/drivers/nw_supplicant_frontend.o
DRV_OBJS += ../src/drivers/nw_wireless_event.o
NEED_SME=y
endif
""")
    wpa_replace('src/drivers/drivers.c', 'const struct wpa_driver_ops *const wpa_drivers[] =',
                'extern const struct wpa_driver_ops wpa_driver_sheng_ops;\n\nconst struct wpa_driver_ops *const wpa_drivers[] =')
    wpa_replace('src/drivers/drivers.c', '#ifdef CONFIG_DRIVER_NL80211\n',
                '#ifdef CONFIG_DRIVER_SHENG\n\t&wpa_driver_sheng_ops,\n#endif\n#ifdef CONFIG_DRIVER_NL80211\n')
    wpa_replace('wpa_supplicant/wpa_supplicant.c', '\tssid->auth_failures++;',
                '#ifdef CONFIG_DRIVER_SHENG\n\tnw_supplicant_auth_failed(wpa_s, reason);\n#endif\n\n\tssid->auth_failures++;')
    wpa_replace('wpa_supplicant/wpa_supplicant.c', '#include "ctrl_iface.h"',
                '#include "ctrl_iface.h"\n#ifdef CONFIG_DRIVER_SHENG\n#include "nw_supplicant_frontend.h"\n#endif')
    for rel, data in staged_wpa.items():
        p = wpa_src / rel
        if not p.exists() or p.read_bytes() != data:
            p.write_bytes(data)
    for rel, src_rel in {
        'src/drivers/driver_sheng.c': 'userspace/driver_sheng.c',
        'src/drivers/nw_control_client.c': 'userspace/nw_control_client.c',
        'src/drivers/nw_control_wire.c': 'src/nw_control_wire.c',
        'src/drivers/nw_supplicant_frontend.c': 'userspace/nw_supplicant_frontend.c',
        'src/drivers/nw_wireless_event.c': 'userspace/nw_wireless_event.c',
        'src/l2_packet/l2_packet_sheng.c': 'userspace/l2_packet_sheng.c',
        'wpa_supplicant/.config': 'userspace/supplicant.config',
    }.items():
        dst = wpa_src / rel
        if dst.is_symlink() or dst.exists():
            dst.unlink()
        dst.symlink_to(ATH_WIFI / src_rel)

    wpa_flags = [
        '-O2', '-g0', '-Wall', '-MMD', '-Werror=implicit-function-declaration',
        '-I' + str(ATH_WIFI / 'include'),
        '-I' + str(ATH_WIFI / 'userspace'),
        '-I' + str(wpa_src / 'wpa_supplicant'),
    ]
    run([
        'make', '-j8', 'wpa_supplicant', 'wpa_cli', 'V=1',
        f'CC={CLANG}',
        f'BUILDDIR={wpa_obj}',
        f'EXTRA_CFLAGS={shlex.join(wpa_flags)}',
        'LDFLAGS=',
    ], cwd=wpa_src / 'wpa_supplicant')

    wifi_bin_dir = OUT / 'bin'
    wifi_bin_dir.mkdir(parents=True, exist_ok=True)
    supplicant_bin = wifi_bin_dir / 'unixnu-wpa_supplicant'
    wpa_cli_bin = wifi_bin_dir / 'wpa_cli'
    shutil.copy2(wpa_src / 'wpa_supplicant/wpa_supplicant', supplicant_bin)
    shutil.copy2(wpa_src / 'wpa_supplicant/wpa_cli', wpa_cli_bin)
    supplicant_bin.chmod(0o755)
    wpa_cli_bin.chmod(0o755)
    for exe in (supplicant_bin, wpa_cli_bin):
        run(['codesign','-f','-s','-','--pagesize','4096','-i','org.unixnu.wifi.'+exe.name,exe])

build_wifi()
