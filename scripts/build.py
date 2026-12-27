import gzip
import hashlib
import io
import json
import os
import re
import shutil
import subprocess
import sys
import tarfile
from email.parser import Parser
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import unquote, quote

ROOT = Path(__file__).resolve().parents[1]
FEED = 'https://dl.openwrt.ai/packages-25.12/mipsel_24kc/kiddin9/'
PROFILE = os.environ['PROFILE']
TARGET = 'CONFIG_TARGET_ramips_mt7621_DEVICE_' + PROFILE + '=y'
NAME = r'[a-zA-Z0-9+._-]+'


def require(ok, message):
    if not ok:
        raise SystemExit(message)


def check():
    info = json.loads((ROOT / 'profiles.json').read_bytes())
    require(info['version_number'] == '25.12.7' and info['arch_packages'] == 'mipsel_24kc'
            and info['linux_kernel']['version'] == '6.12.122', 'Release mismatch')
    require(PROFILE == 'xiaomi_mi-router-cr6608' and PROFILE in info['profiles'] and
            'xiaomi,mi-router-cr6608' in info['profiles'][PROFILE]['supported_devices'], 'Not CR6608')
    print(info['profiles'][PROFILE]['titles'])


def fetch(filename):
    try:
        return subprocess.check_output(['curl', '-fsSL', '--proto', '=https', '--retry', '3',
                                        '--retry-all-errors', '--connect-timeout', '15',
                                        '--max-time', '120', FEED + quote(filename, safe='+')])
    except subprocess.CalledProcessError as exc:
        raise ConnectionError('Download failed: ' + FEED + filename) from exc


class Listing(HTMLParser):
    def __init__(self):
        super().__init__()
        self.files = {}

    def handle_starttag(self, tag, attrs):
        if tag == 'a':
            file = unquote(dict(attrs).get('href') or '').split('/')[-1]
            if file.endswith(('_all.ipk', '_mipsel_24kc.ipk')):
                self.files.setdefault(file.split('_')[0], (file, None))


def catalog():
    try:
        blocks = gzip.decompress(fetch('Packages.gz')).decode().strip().split('\n\n')
        index = {}
        for block in blocks:
            item = Parser().parsestr(block)
            if item['Architecture'] in ('all', 'mipsel_24kc') and item['Filename']:
                index[item['Package']] = (item['Filename'].removeprefix('./'), item['SHA256sum'])
        if 'luci-app-passwall' in index:
            return index
    except (ConnectionError, gzip.BadGzipFile, EOFError):
        pass
    print('No usable Packages.gz; using HTTPS directory listing without index hashes')
    listing = Listing()
    listing.feed(fetch('').decode())
    return listing.files


def member(data, name):
    with tarfile.open(fileobj=io.BytesIO(data)) as archive:
        for entry in archive:
            if entry.isfile() and entry.name.removeprefix('./') == name:
                return archive.extractfile(entry).read()
    raise SystemExit('Missing IPK member: ' + name)


def configure():
    check()
    base = ['CONFIG_TARGET_ramips=y', 'CONFIG_TARGET_ramips_mt7621=y', TARGET,
            '# CONFIG_USE_APK is not set', '# CONFIG_PACKAGE_dnsmasq is not set',
            'CONFIG_KERNEL_BUILD_USER="395392372"', 'CONFIG_KERNEL_BUILD_DOMAIN="xiaohei"',
            'CONFIG_LUCI_LANG_zh_Hans=y', 'CONFIG_PACKAGE_opkg=y', 'CONFIG_PACKAGE_dnsmasq-full=y']
    conf = Path('.config')

    def expand(lines):
        conf.write_text('\n'.join(lines) + '\n')
        subprocess.run(['make', 'defconfig'], check=True)
        return set(conf.read_text().splitlines())

    defaults = expand(base)
    require(TARGET in defaults and 'CONFIG_PACKAGE_kmod-mt7915-firmware=y' in defaults,
            'CR6608 target or wireless firmware not selected')
    source = set(re.findall(r'^Package: (\S+)', Path('tmp/.packageinfo').read_text(), re.M))
    cache = ROOT / 'ai-cache'
    pinned = json.loads((cache / 'index.json').read_bytes())
    ai = dict(pinned)
    queried = False
    local, external, pending = set(), {}, []
    for line in (ROOT / 'packages.txt').read_text(encoding='utf-8-sig').splitlines():
        name = line.split('#')[0].strip()
        if name:
            pending.append((name.removeprefix('ai:'), name.startswith('ai:')))
    folder = Path('ai-ipks')
    folder.mkdir(exist_ok=True)
    while pending:
        name, force = pending.pop()
        require(re.fullmatch(NAME, name), 'Invalid package: ' + name)
        if name in external or (name in local and not force):
            continue
        if name == 'libopenssl3' and 'libopenssl' in source:
            name = 'libopenssl'
        if name in source and not force and name not in pinned:
            local.add(name)
        else:
            if name not in ai and not queried:
                print('Not cached or in source: ' + name, flush=True)
                try:
                    ai = {**catalog(), **pinned}
                except ConnectionError as exc:
                    raise SystemExit(f'::error::Cannot resolve {name}: {exc}') from exc
                queried = True
            require(name in ai and not name.startswith('kmod-'), 'Unavailable package: ' + name)
            filename, expected = ai[name]
            require(re.fullmatch(r'[\w.+~:@-]+\.ipk', filename), 'Invalid IPK filename')
            if name in pinned:
                require(expected and (cache / filename).is_file(), 'Missing pinned IPK: ' + filename)
                data = (cache / filename).read_bytes()
                print('Using openwrt.ai cache: ' + filename)
            else:
                try:
                    data = fetch(filename)
                except ConnectionError as exc:
                    raise SystemExit(f'::error::{exc}') from exc
            digest = hashlib.sha256(data).hexdigest()
            require(not expected or digest == expected, 'Checksum mismatch: ' + name)
            meta = Parser().parsestr(member(member(data, 'control.tar.gz'), 'control').decode())
            require(meta['Package'] == name and meta['Architecture'] in ('all', 'mipsel_24kc'), name)
            external[name] = (filename, digest)
            local.discard(name)
            (folder / (name + '.ipk')).write_bytes(data)
            for dep in meta.get('Depends', '').split(','):
                choices = [v.strip().split()[0] for v in dep.split('|') if v.strip()]
                if not choices:
                    continue
                dep = next((v for v in choices if v in source or v in ai), choices[0])
                if dep not in ('libc', 'kernel', 'dnsmasq', 'libgcc'):
                    pending.append((dep, False))
        if name.startswith('luci-') and not name.startswith('luci-i18n-'):
            stem = re.sub('^luci-(app-|mod-|proto-|theme-)?', '', name)
            for key in {stem, name[5:]}:
                lang = 'luci-i18n-' + key + '-zh-cn'
                if lang in ai or lang in source:
                    pending.append((lang, lang in ai and name in external))
    config = expand(base + ['CONFIG_PACKAGE_' + n + '=y' for n in sorted(local - {'dnsmasq-full'})])
    for line in [TARGET, *base[5:7], 'CONFIG_PACKAGE_opkg=y']:
        require(line in config, 'Config missing: ' + line)
    require('CONFIG_USE_APK=y' not in config and 'CONFIG_PACKAGE_dnsmasq=y' not in config,
            'Unexpected APK or dnsmasq configuration')
    for name in local:
        require('CONFIG_PACKAGE_' + name + '=y' in config, 'Not selectable: ' + name)
    path = Path('package/Makefile')
    text = path.read_text()
    marker = 'install $$(cat $(TMP_DIR)/opkg_install_list)'
    require(text.count(marker) == 1, 'Unknown OPKG install rule')
    path.write_text(text.replace(marker, marker + ' $(wildcard $(TOPDIR)/ai-ipks/*.ipk)'))
    status = Path('feeds/luci/modules/luci-mod-status/htdocs/luci-static/resources/view/status/include/10_system.js')
    text = status.read_text()
    require('boardinfo.model' in text, 'Unknown LuCI status page')
    status.write_text(text.replace('boardinfo.model', "'xiaohei'"))
    Path('requested.json').write_text(json.dumps(sorted(local | external.keys())))
    Path('sources.json').write_text(json.dumps({'feed': FEED, 'ipks': external}, indent=2))


def verify_device(meta):
    # With non-default compatibility versions, the legacy list can contain migration warnings.
    devices = meta.get('new_supported_devices', meta.get('supported_devices'))
    version = meta.get('version', {})
    require(isinstance(devices, list) and 'xiaomi,mi-router-cr6608' in devices
            and version.get('target') == 'ramips/mt7621' and version.get('board') == PROFILE,
            'Wrong device metadata: ' + json.dumps(meta))
    print('Verified CR6608 image:', version, 'compat:', meta.get('compat_version'))


def verify():
    headers = list(Path('build_dir').glob('target-*/linux-ramips_mt7621/linux-6.12.122/include/generated/compile.h'))
    require(any('"395392372"' in f.read_text() and '"xiaohei"' in f.read_text() for f in headers),
            'Kernel build identity missing')
    out = Path('bin/targets/ramips/mt7621')
    images = [f for f in out.glob('*-' + PROFILE + '-*') if f.name.endswith(('.bin', '.itb', '.img', '.img.gz', '.tar'))]
    upgrades = [f for f in images if f.name.endswith('-squashfs-sysupgrade.bin')]
    require(len(upgrades) == 1, 'No unique sysupgrade image; check flash size and profile')
    meta = json.loads(subprocess.check_output(['staging_dir/host/bin/fwtool', '-i', '-', str(upgrades[0])]))
    verify_device(meta)
    manifests = list(out.glob('*.manifest'))
    requested = set(json.loads(Path('requested.json').read_text()))
    requested.add('kmod-mt7915-firmware')
    require(manifests, 'Missing package manifest')
    for manifest in manifests:
        installed = {s.split()[0] for s in manifest.read_text().splitlines() if s.strip()}
        if 'libopenssl3' in installed:
            installed.add('libopenssl')
        missing = requested - installed
        require(not missing, 'Missing packages: ' + str(missing))
    dest = ROOT / 'release'
    dest.mkdir(exist_ok=True)
    for f in images + manifests + [Path('sources.json'), headers[0], Path('.config')]:
        shutil.copyfile(f, dest / ('build.config' if f.name == '.config' else f.name))
    (dest / 'sha256sums').write_text(''.join(hashlib.sha256(f.read_bytes()).hexdigest() + '  ' + f.name + '\n' for f in images))


if __name__ == '__main__':
    {'check': check, 'configure': configure, 'verify': verify}[sys.argv[1]]()
