project('lumen-player', version: '1.0', license: 'GPL-2.0-or-later', meson_version: '>= 0.62')

# Every part of Lumen installs into the same places: programs in bindir,
# Python modules in share/lumen-wm. That is the contract between repositories.
prefix = get_option('prefix')
bindir = prefix / get_option('bindir')
datadir = get_option('datadir')
pkgdatadir = datadir / 'lumen-wm'

conf = configuration_data()
conf.set('domain', meson.project_name())
conf.set('localedir', prefix / get_option('localedir'))
conf.set('themedir', prefix / datadir / 'themes')
conf.set('pkgdatadir', prefix / pkgdatadir)
conf.set('bindir', bindir)
conf.set('sysconfdir', prefix / get_option('sysconfdir'))

foreach t : ['lumen-player']
  configure_file(input: 'src' / t + '.py.in', output: t, configuration: conf,
                 install_dir: get_option('bindir'), install_mode: 'rwxr-xr-x')
endforeach

foreach m : ['lumen_player_mpris', 'lumen_player_mpv', 'lumen_player_queue', 'lumen_player_sound',
             'lumen_player_tags', 'lumen_player_visual']
  configure_file(input: 'src' / m + '.py.in', output: m + '.py', configuration: conf, install_dir: pkgdatadir)
endforeach

install_data('data/lumen-player.desktop', install_dir: datadir / 'applications')

if get_option('nls')
  subdir('po')
endif
