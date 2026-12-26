# desk20 WCN6855

The macOS 26C5035r kernel uses the iPhoneOS arm64e link platform.
The supplicant and CLI use the macOS SDK. The network bridge uses en0;
it does not implement Apple's AirPort menu.

Under `migration/build`, use Ath12kWifi commit
`28de7b91d7a880682b777e0e3564245a99dbc3f5` as `Ath12kWifi19`.
Populate its `deps/linux` with Linux v7.0.14 and `deps/wpa_supplicant-2.12`
from the upstream release. Keep `wpa_supplicant-2.12.tar.gz` in
`migration/build` alongside `amss.bin`, `m3.bin`, `regdb.bin` and
`board-2.bin` from linux-firmware `ath11k/WCN6855/hw2.0/`.

From the project root:

```sh
source ./env.sh
LIUQIN_ATH_WIFI_DIR="$PWD/migration/build/Ath12kWifi19" python3 device/drivers/LiuqinWireless/build-liuqin-wireless.py --mac001
python3 scripts/build-wpa-mac001.py
python3 scripts/native-runtime-mac001.py --wireless
```

Use `migration/build/runtime-wifi` for both the owner trust bundle and
desktop addon. On the tablet, use a privileged terminal:

```sh
sudo /private/var/ngpu/bin/wpa_cli -p /private/var/ngpu -i en0
```

Run `status`, `scan`, then `scan_results` after the scan event.
The `[wifi]` record reports radio stage (`st` negative on initialization
failure), control owner (`ctl`), last scan count (`aps`), and first IPv4
address class (`ipv4`: 0 absent, 1 link-local, 2 other). An address alone
does not establish DHCP success or connectivity.
