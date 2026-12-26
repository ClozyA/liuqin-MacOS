#!/usr/bin/env python3
"""Build the native macOS IO80211-facing ShengEthernet archive and qualify both family vtables."""
from pathlib import Path
import hashlib, json, os, struct, subprocess


def require(ok, message):
    if not ok:
        raise RuntimeError(message)


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def object_info(raw):
    require(struct.unpack_from('<I', raw)[0] == 0xfeedfacf, 'arm64 Mach-O object')
    sections = []
    st = None
    at = 32
    for _ in range(struct.unpack_from('<I', raw, 16)[0]):
        cmd, size = struct.unpack_from('<II', raw, at)
        if cmd == 2:
            st = at
        if cmd == 0x19:
            for i in range(struct.unpack_from('<I', raw, at + 64)[0]):
                s = at + 72 + i * 80
                sections.append((s, *struct.unpack_from('<QQI', raw, s + 32)))
        at += size
    sy, count, strings, _ = struct.unpack_from('<4I', raw, st + 8)
    symbols = []
    for i in range(count):
        ix, kind, _, _, va = struct.unpack_from('<IBBHQ', raw, sy + i * 16)
        name = raw[strings + ix:raw.index(b'\0', strings + ix)].decode()
        symbols.append((name, va, kind))
    reloc = {}
    for s, va, size, off in sections:
        ro, rc = struct.unpack_from('<II', raw, s + 56)
        for i in range(rc):
            delta, word = struct.unpack_from('<II', raw, ro + i * 8)
            if word >> 27 & 1 and word >> 28 == 11:
                reloc[va + delta] = (symbols[word & 0xffffff][0], struct.unpack_from('<Q', raw, off + delta)[0])
    return symbols, reloc


def main():
    tree = Path.cwd()
    device = Path(os.environ['UNIXNU_DEVICE'])
    out = tree / 'build/liuqin-identity-ethernet'
    out.mkdir(parents=True, exist_ok=True)
    source = device / 'package/ShengEthernet.cpp'
    fixture = device / 'scripts/net-ether-26C5035r.json'
    abi = json.loads(fixture.read_text())
    slide = int(abi['collection_slide'], 16)
    kc = Path(os.environ['UNIXNU_KERNELCACHE'])
    require(sha(kc) == abi['kernelcache_sha256'] == 'd1003b5143ffd88439b4d45b6017f587171cfe6855660bed05370a2ea5db9fe9', 'pinned KC identity')
    record = json.loads((tree / 'build/xnu/ios-obj/DEVELOPMENT_ARM64_BCM2837/iokit/DEVELOPMENT/IOPlatformExpert.cpo.json').read_text().strip().rstrip(','))
    include = out / 'include/IOKit'
    include.mkdir(parents=True, exist_ok=True)
    if not (include / 'network').exists():
        (include / 'network').symlink_to(device / 'drivers/LiuqinIdentityEthernet/network', target_is_directory=True)
    sdk = subprocess.check_output(['xcrun', '--sdk', 'macosx', '--show-sdk-path'], text=True).strip()
    obj = out / 'ShengEthernet.o'
    cmd = []
    args = record['arguments']
    i = 0
    while i < len(args):
        v = args[i]
        if v == record['file']:
            cmd.append(str(source))
        elif v == '-o':
            cmd += ['-o', str(obj)]
            i += 1
        elif v in ['-MF', '-MT', '-MJ']:
            i += 1
        elif v == '-Xclang' and args[i + 1].startswith('-W'):
            i += 1
        elif not v.startswith('-W'):
            cmd.append(v)
        i += 1
    cmd += ['-I', str(out / 'include'), '-I', str(device / 'package'), '-I', str(tree / '.cache/xnu-work/osfmk'),
            '-idirafter', f'{sdk}/System/Library/Frameworks/Kernel.framework/Headers',
            f'-DSHENG_ETHERNET_CONTROLLER_SIZE={abi["instance_size"]}',
            f'-DSHENG_ETHERNET_INTERFACE_SIZE={abi["interface_instance_size"]}',
            '-Wall', '-Wextra', '-Werror', '-Wno-error', '-Wno-unused-parameter', '-Wno-unnecessary-virtual-specifier',
            '-Wno-c99-designator', '-Wno-reorder-init-list', '-Wno-deprecated-enum-enum-conversion',
            '-Wno-deprecated-anon-enum-enum-conversion', '-Wno-overriding-option', '-Wno-missing-designated-field-initializers',
            '-Wno-deprecated-declarations']
    (out / 'compile-command.json').write_text(json.dumps(cmd, indent=2) + '\n')
    result = subprocess.run(cmd, cwd=record['directory'], stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
    (out / 'compile.log').write_text(result.stdout)
    require(result.returncode == 0, result.stdout[-8000:])
    raw = obj.read_bytes()
    symbols, reloc = object_info(raw)
    found = {n for n, _, _ in symbols}
    pure = int(abi['pure_target'], 16)
    bindings = {n: int(v, 16) + slide for n, v in abi['bindings'].items()}
    family = tuple(f'{len(c)}{c}' for c in ('IONetworkController', 'IOEthernetController', 'IONetworkMedium',
                                           'IONetworkInterface', 'IOEthernetInterface', 'IOOutputQueue'))
    base_slots = int(abi['base_slots'])
    used = {n for n, _, k in symbols if k == 1 and any(c in n for c in family)}

    def family_vtable(cls, base, slot_pairs):
        vt = f'__ZTV{len(cls)}{cls}'
        own = (f'__ZN{len(cls)}{cls}', f'__ZNK{len(cls)}{cls}')
        require(vt in found, f'{vt} missing from object')
        va = next(v for n, v, _ in symbols if n == vt)
        entries = [reloc.get(va + 16 + 8 * i) for i in range(len(slot_pairs) + 1)]
        require(all(entries[:len(slot_pairs)]) and entries[len(slot_pairs)] is None,
                f'{vt}: exactly the {len(slot_pairs)} {base} entries')
        override_slot = {}
        for i, (name, word) in enumerate(entries[:len(slot_pairs)]):
            target, diversity = slot_pairs[i]
            require(word >> 63 and word >> 48 & 1 and word >> 49 & 3 == 0 and (word >> 32) & 0xffff == diversity,
                    f'{vt} slot {i} ({name}) signed with original diversity {diversity:#x}')
            if name.startswith(own):
                override_slot[name[len(own[0]) if name.startswith(own[0]) else len(own[1]):]] = i
            elif any(c in name for c in family):
                require(target != pure, f'{vt} slot {i}: abstract original slot implemented')
                require(bindings.setdefault(name, target + slide) == target + slide,
                        f'{vt} slot {i} ({name}) conflicts with original target')
            else:
                require(i < base_slots, f'{vt} slot {i} ({name}) outside IOService slots')
        for name in sorted(used - set(bindings)):
            tail = next((name[len(q):] for q in (f'__ZN{len(base)}{base}', f'__ZNK{len(base)}{base}') if name.startswith(q)), None)
            if tail in override_slot:
                bindings[name] = slot_pairs[override_slot[tail]][0] + slide
        used.update(e[0] for e in entries[:len(slot_pairs)] if not e[0].startswith(own) and any(c in e[0] for c in family))
        return vt

    eth_slots = [(int(t, 16), int(d, 16)) for t, d in abi['slots']]
    interface_slots = [(int(t, 16), int(d, 16)) for t, d in abi['interface_slots']]
    eth_vt = family_vtable('ShengEthernet', 'IOEthernetController', eth_slots)
    interface_vt = family_vtable('ShengWifiInterface', 'IOEthernetInterface', interface_slots)
    for name in sorted(used - set(bindings)):
        require(False, f'{name}: no binding')
    asm = '.text\n.p2align 2\n'
    addresses = ''
    for name in sorted(used):
        va = bindings[name]
        if name.endswith('10gMetaClassE') or name.startswith('__ZTV'):
            addresses += f'.globl {name}\n.set {name}, {va:#x}\n'
        else:
            addresses += f'.globl {name}.original\n.set {name}.original, {va:#x}\n'
            asm += f'.globl {name}\n{name}:\n bti c\n b {name}.original\n'
    for stem, text in [('eth-bindings', asm), ('eth-addresses', addresses)]:
        (out / (stem + '.S')).write_text(text)
        subprocess.run([args[0], '-target', 'arm64e-apple-ios17.0', '-c', out / (stem + '.S'), '-o', out / (stem + '.o')], check=True)
    late = out / 'ShengEthernet.late.o'
    subprocess.run(['llvm-objcopy', '--remove-section=__DATA,__mod_init_func', '--globalize-symbol=__GLOBAL__sub_I_ShengEthernet.cpp',
                    obj, late], check=True)
    archive = out / 'libLiuqinIdentityEthernet.a'
    archive.unlink(missing_ok=True)
    subprocess.run(['llvm-ar', 'rcsD', archive, late, out / 'eth-bindings.o', out / 'eth-addresses.o'], check=True)
    summary = {'status': 'PASS', 'source_sha256': sha(source), 'fixture_sha256': sha(fixture),
               'vtables': {eth_vt: len(eth_slots), interface_vt: len(interface_slots)},
               'archive_sha256': sha(archive), 'bindings': {n: hex(bindings[n]) for n in sorted(used)}}
    (out / 'build-report.json').write_text(json.dumps(summary, indent=2) + '\n')
    print(f'A7 ShengEthernet ABI PASS: {eth_vt} ({len(eth_slots)} slots), {interface_vt} ({len(interface_slots)} slots), {len(used)} bindings')


if __name__ == '__main__':
    main()
