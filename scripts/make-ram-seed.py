#!/usr/bin/env python3
"""Create the disposable 2 GiB RAM-only macOS 27.3 Data seed (mac001)."""
import json, os, secrets, subprocess, sys
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]
CORE = ROOT / 'core/UniXNU'
DEVICE = ROOT / 'device'
os.chdir(CORE)
sys.path.insert(0, str(CORE / 'scripts'))
from unixnu.cli import parser
from unixnu.config import Context
from unixnu.ipsw import Ipsw
ctx = Context(parser().parse_args(['build', 'payload', '-D', str(DEVICE)]))
image = Ipsw(ctx).disk_image('OS')
print('OS image:', image, image.stat().st_size, flush=True)
cfg = (DEVICE / 'configs/liuqin_macos27_defconfig').read_text()
uid = next(line.split('"')[1] for line in cfg.splitlines()
           if line.startswith('CONFIG_XNU_OWNER_DATA_VOLUME_UUID='))
seed = CORE / 'build/ram-data.dbr'
seed.parent.mkdir(exist_ok=True)
if seed.exists():
    raise SystemExit(f'refusing to overwrite existing {seed}')
account = json.dumps({'name': 'unixnu', 'password': 'liuqin-mac001-test'}).encode()
env = dict(os.environ, SSL_CERT_FILE='/etc/ssl/cert.pem', PYTHONPATH=str(CORE / 'scripts'))
cmd = ['sudo', '-n', sys.executable, str(CORE / 'scripts/make-macos-data-seed.py'),
       str(image), str(seed), '--gib', '2', '--volume-uuid', uid,
       '--user-stdin', '--skip-setup', '--auto-login']
print('running:', ' '.join(cmd), flush=True)
subprocess.run(cmd, input=account, check=True, env=env)
subprocess.run(['sudo', '-n', 'chown', f'{os.getuid()}:{os.getgid()}', str(seed)], check=True)
print('seed ready:', seed, seed.stat().st_size, flush=True)
