#!/usr/bin/env python3
"""Assemble the portable liuqin-mac001 source archive (source + scripts + docs, no build products).

Usage:
  python3 scripts/make-release-mac001.py [--with-git] [-o OUTPUT]

--with-git includes the root .git directory so the extracted archive can be pushed directly
to GitHub (after `git remote add origin <url>`).  Without it, the archive is a plain source tree.
Apple IPSW/kernelcache, Data seed, build outputs, Mesa/feeds caches and proprietary firmware are excluded.
"""
import argparse
from pathlib import Path
import tarfile

ROOT = Path(__file__).resolve().parents[1]
INCLUDE = [
    'README.md', 'AGENTS.md', '.gitignore', 'env.sh', 'kernelcache.path', 'docs', 'firmware',
    'shim', 'shim-tools', 'scripts', 'patches', 'device',
    'core/device', 'core/UniXNU', 'core/ionetworking', 'core/mac-inputs', 'migration', 'tools',
]
# Directory basenames never included anywhere (except .git when --with-git).
SKIP_DIRS = {'.git', '.cache', '__pycache__', 'node_modules'}
# Paths relative to ROOT excluded entirely (build products / generated / large inputs).
# Do not use the basename "build": core/UniXNU/tests/build and migration/tests/build are source tests.
SKIP_PATHS = {
    'build', 'images', 'logs', 'releases', 'refs',
    'core/UniXNU/build', 'core/UniXNU/out', 'core/UniXNU/.cache',
    'core/UniXNU/docs', 'shim/out',
    'migration/build', 'migration/.cache', 'migration/docs',
    'migration/backup-desk28', 'migration/backup-keyboard',
    'migration/drivers/NativeMetal/target',
    'tools/ipsw', 'tools/ipsw.tar.gz', 'tools/manpages', 'tools/llvm-root',
    'tools/lld-root', 'tools/spirv-tools-src', 'tools/spirv-tools-build', 'tools/spirv-val',
    'device/.cache',
}
SKIP_SUFFIXES = {'.pyc', '.pyo', '.dbr', '.img', '.simg', '.tar.xz', '.log', '.DS_Store'}


def skip_file(path: Path) -> bool:
    if path.name == '.DS_Store' or path.suffix in SKIP_SUFFIXES:
        return True
    if path.is_symlink():
        target = str(path.readlink())
        if target.startswith('/Users/') or target.startswith('/Volumes/'):
            return True
    return False


def add(tf: tarfile.TarFile, path: Path, arc: str, include_git: bool) -> None:
    rel = path.relative_to(ROOT).as_posix()
    in_git = include_git and (rel == '.git' or rel.startswith('.git/'))
    if not in_git and rel != '.' and any(rel == p or rel.startswith(p + '/') for p in SKIP_PATHS):
        return
    if path.is_symlink():
        if not in_git and skip_file(path):
            return
        tf.add(path, arcname=arc, recursive=False)
        return
    if path.is_dir():
        if not in_git and path.name in SKIP_DIRS:
            return
        for child in sorted(path.iterdir()):
            add(tf, child, f'{arc}/{child.name}' if arc else child.name, include_git)
    elif path.is_file():
        if not in_git and skip_file(path):
            return
        tf.add(path, arcname=arc, recursive=False)


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--with-git', action='store_true', help='include the root .git directory')
    ap.add_argument('-o', '--output', type=Path, default=ROOT / 'releases' / 'liuqin-mac001.tar.xz')
    args = ap.parse_args()
    out = args.output
    out.parent.mkdir(parents=True, exist_ok=True)
    with tarfile.open(out, 'w:xz', preset=6) as tf:
        # Root .git first when requested; normal sources next.
        if args.with_git and (ROOT / '.git').is_dir():
            for child in sorted((ROOT / '.git').iterdir()):
                add(tf, child, f'.git/{child.name}', include_git=True)
        for name in INCLUDE:
            p = ROOT / name
            if p.exists():
                add(tf, p, name, include_git=args.with_git)
    print(out, out.stat().st_size)


if __name__ == '__main__':
    main()
