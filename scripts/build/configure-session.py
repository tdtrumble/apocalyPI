#!/usr/bin/env python3
"""Install ES systems and user-session configuration on a provisioned target."""
import argparse
from pathlib import Path
import pwd
import re
import shutil
import xml.etree.ElementTree as ET


def configure(username):
    account = pwd.getpwnam(username)
    home = Path(account.pw_dir)
    roms = home / 'RetroPie/roms'
    for system in ('gb', 'gbc', 'nes', 'gamegear', 'pcengine', 'apocalypi'):
        (roms / system).mkdir(parents=True, exist_ok=True)
    # ES displays a system only when a matching file exists.
    (roms / 'apocalypi/Open Library.apocalypi').write_text('apocalyPI offline catalog\n')
    tree = ET.Element('systemList')
    for system, fullname, extensions, platform, theme in [
        ('gb', 'Game Boy', '.gb .GB .zip .ZIP .7z .7Z', 'gb', 'gb'),
        ('gbc', 'Game Boy Color', '.gbc .GBC .zip .ZIP .7z .7Z', 'gbc', 'gbc'),
        ('nes', 'Nintendo Entertainment System', '.nes .NES .zip .ZIP .7z .7Z', 'nes', 'nes'),
        ('gamegear', 'Sega Game Gear', '.gg .GG .zip .ZIP .7z .7Z', 'gamegear', 'gamegear'),
        ('pcengine', 'TurboGrafx-16', '.pce .PCE .zip .ZIP .7z .7Z', 'pcengine', 'pcengine'),
        ('apocalypi', 'apocalyPI Library', '.apocalypi', '', 'apocalypi'),
    ]:
        node = ET.SubElement(tree, 'system')
        values = dict(name=system, fullname=fullname, path=str(roms / system), extension=extensions,
            command='/usr/local/bin/apocalypi-controller' if system == 'apocalypi' else
                '/opt/retropie/supplementary/runcommand/runcommand.sh 0 _SYS_ ' + system + ' %ROM%',
            platform=platform, theme=theme)
        for name, value in values.items():
            ET.SubElement(node, name).text = value
    config = home / '.emulationstation'
    config.mkdir(exist_ok=True)
    # ES resolves resources here before its compiled-in resources.
    resources = config / 'resources'
    resources.mkdir(exist_ok=True)
    shutil.copy2('/usr/share/apocalypi/boot.svg', resources / 'splash.svg')
    systems = config / 'es_systems.cfg'
    if systems.exists() and not systems.with_suffix('.cfg.pre-apocalypi').exists():
        shutil.copy2(systems, systems.with_suffix('.cfg.pre-apocalypi'))
    ET.ElementTree(tree).write(systems, encoding='utf-8', xml_declaration=True)
    settings = config / 'es_settings.cfg'
    # ES uses multiple top-level XML elements, so update literal settings without reserializing as a tree.
    text = settings.read_text() if settings.exists() else ''
    for kind, name, value in [('string', 'ThemeSet', 'carbon'), ('bool', 'ShowExit', 'true'), ('string', 'UIMode', 'Full')]:
        text = re.sub(rf'<{kind}\s+name="{name}"[^>]*/>\s*', '', text)
        text += f'<{kind} name="{name}" value="{value}" />\n'
    settings.write_text(text)
    for system, core in [('gb', 'lr-gambatte'), ('gbc', 'lr-gambatte'),
                         ('nes', 'lr-quicknes'), ('gamegear', 'lr-genesis-plus-gx'),
                         ('pcengine', 'lr-beetle-pce-fast')]:
        path = Path('/opt/retropie/configs') / system / 'emulators.cfg'
        text = path.read_text()
        # RetroPie's INI reader truncates commands with escaped ROM quotes.
        # Carry the hardware-tested development-card repair into fresh images.
        text = text.replace('\\"%ROM%\\"', '%ROM%')
        text = re.sub(r'^default\s*=.*$', 'default = "' + core + '"', text, flags=re.M)
        if not re.search(r'^default\s*=', text, re.M):
            text += '\ndefault = "' + core + '"\n'
        path.write_text(text)
    desktop = home / 'Desktop'
    desktop.mkdir(exist_ok=True)
    shortcut = desktop / 'apocalypi.desktop'
    shutil.copy2('/usr/share/applications/apocalypi.desktop', shortcut)
    shortcut.chmod(0o755)
    profile = home / '.bash_profile'
    text = profile.read_text() if profile.exists() else '[ -f "$HOME/.profile" ] && . "$HOME/.profile"\n'
    text = re.sub(r'\n# BEGIN apocalyPI.*?# END apocalyPI\n', '\n', text, flags=re.S)
    text += '\n# BEGIN apocalyPI\nif [ "$(tty)" = /dev/tty1 ] && [ -z "${DISPLAY:-}" ]; then\n    exec /usr/local/bin/apocalypi-session\nfi\n# END apocalyPI\n'
    profile.write_text(text)
    dropin = Path('/etc/systemd/system/getty@tty1.service.d')
    dropin.mkdir(parents=True, exist_ok=True)
    (dropin / 'apocalypi-autologin.conf').write_text('[Unit]\nRequires=apocalypi-state.service\nAfter=apocalypi-state.service\n\n[Service]\nExecStart=\nExecStart=-/sbin/agetty --autologin ' + username + ' --noclear %I $TERM\n')
    return home


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('username')
    configure(parser.parse_args().username)
