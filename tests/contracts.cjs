// Read-only cross-file contracts. Run with node tests/contracts.cjs.
function verify(read) {
  const inc = 'live/config/includes.chroot/';
  const desktop = inc + 'etc/xdg/labwc/';
  const xml = read(desktop + 'rc.xml');
  const menu = read(desktop + 'menu.xml');
  const packages = read('live/config/package-lists/klart.list.chroot').trim().split(/\s+/);
  const build = read('scripts/build');
  const ci = read('.github/workflows/live.yml');
  const check = read('scripts/check-iso');
  const launcher = read(inc + 'usr/local/bin/klart');
  let assertions = 0;
  function expect(condition, message) {
    if (!condition) throw new Error(message);
    assertions++;
  }
  expect(packages.length === new Set(packages).size, 'Duplicate packages');
  const providers = {'nm-connection-editor':'network-manager-gnome', nmtui:'network-manager', top:'procps', busctl:'systemd-sysv', wpctl:'wireplumber'};
  for (const match of (xml + menu).matchAll(/command="([^"]+)"/g)) {
    const [name, arg] = match[1].replace(/^sh -c '/, '').split(' ');
    if (name === 'klart') {
      expect(['scratch','notes','settings','search','power','lock','files','apps','terminal','ai','shortcuts','meny','welcome','klipp'].includes(arg) && launcher.includes('"'+arg+'"'), match[1]);
    } else {
      expect(packages.includes(providers[name] || name), 'Missing provider for '+name);
    }
  }
  for (const pkg of ['gir1.2-gtklayershell-0.1','gir1.2-libxfce4windowing-0.0','wdisplays','gvfs']) {
    expect(packages.includes(pkg), 'Missing GTK dependency ' + pkg);
  }
  expect(xml.includes(" open 1 as 1 files 0 || klart files'") && menu.includes('command="klart files"'), 'Native explorer');
  expect(read(desktop+'autostart').includes('klart-vakt >>"$log" 2>&1 &'), 'Desktop startup under klart-vakt');
  const keys = [...xml.matchAll(/keybind key="([^"]+)"/g)].map(m=>m[1]);
  expect(keys.length >= 15 && new Set(keys).size === keys.length, 'Key conflicts');
  for (const key of ['W-space','W-t','W-e','W-n','W-s','W-i','W-m','A-Tab','A-S-Tab','A-F4']) {
    expect(keys.includes(key), 'Missing key '+key);
  }
  // Switching goes to KLART's switcher over D-Bus, never Labwc's own window list.
  const bus = 'busctl --user call se.klart.Workspace /se/klart/Workspace org.gtk.Actions Activate sava{sv} ';
  // Sök too, and never without an answer: the launcher has a simpler one if the desktop is not there.
  expect(xml.includes(`key="W-space"><action name="Execute" command="sh -c '${bus.replace('call', '--timeout=2 call')}open 1 as 1 search 0 || KLART_RESERV=1 klart search'"/>`), 'Super+Space opens Sök');
  expect(!/<regions>|NextWindow|PreviousWindow|klart layout|klart focus/.test(xml + menu), 'No old layouts or switcher');
  expect(xml.includes('key="A-Tab"><action name="Execute" command="'+bus+'switch 1 i 1 0"/>'), 'Alt+Tab opens the switcher');
  expect(xml.includes('key="A-S-Tab"><action name="Execute" command="'+bus+'switch 1 i 0 0"/>'), 'Alt+Shift+Tab goes back');
  for (let n = 1; n <= 9; n++) {
    expect(xml.includes('key="W-'+n+'"><action name="Execute" command="'+bus+'window 1 i '+n+' 0"/>'), 'Super+'+n);
  }
  expect(!/Minne|Temperatur|Processor/.test(menu), 'Keep diagnostics off root menu');
  expect(!launcher.includes('shell=True'), 'Never pass queries to the shell');
  for (const opt of ['--architecture amd64','--distribution trixie','--debian-installer live','--binary-image iso-hybrid']) {
    expect(build.includes(opt), 'Missing '+opt);
  }
  expect(build.includes('sha256sum -c SHA256SUMS'), 'Unverified digest');
  expect(build.includes('scripts/check-iso') && ['UEFI','BIOS','squashfs','initrd','vmlinuz'].every(x=>check.includes(x)), 'Missing ISO checks');
  expect(ci.includes('needs: verify') && ci.includes('make test') && ci.includes('make iso'), 'CI dependencies');
  const publish = read('scripts/publish-iso');
  expect(ci.includes('contents: read') && ci.includes('github.event.repository.private') &&
         ci.includes("github.ref == 'refs/heads/main'") && ci.includes('persist-credentials: false'), 'Private main only');
  expect(ci.includes('bash scripts/publish-iso') && publish.includes('gh release create') &&
         publish.includes('--prerelease') && publish.includes('--target "$GITHUB_SHA"'), 'Release contract');
  expect(build.includes('etc/klart-build') && check.includes('etc/klart-build') && check.includes('cmp -'), 'Embedded revision');
  expect(!build.includes('partman-auto') && !build.includes('preseed.cfg'), 'No unattended partitioning');
  return assertions;
}
if (typeof module !== 'undefined') {
  module.exports = verify;
  if (require.main === module) {
    const count = verify(path => require('node:fs').readFileSync(path, 'utf8'));
    console.log(count + ' contracts passed');
  }
}
