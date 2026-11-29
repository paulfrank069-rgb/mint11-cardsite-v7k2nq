Mint 11 icon handoff — option A Ruby Stack (Frank approved 30 Nov 2026, Asia/Bangkok).

Binary icons are in icons.tar.gz.b64 (base64 of a tar.gz). Do not copy the .b64
file onto the site. Unpack, verify, then replace money/icons/ at the same names.

  mkdir -p /tmp/mint11-icons
  base64 -d cc_handoff/icons/icons.tar.gz.b64 | tar -xz -C /tmp/mint11-icons
  (cd /tmp/mint11-icons && sha256sum -c "$PWD/../../cc_handoff/icons/SHA256SUMS.txt")
  # If that path is wrong, copy SHA256SUMS.txt into /tmp/mint11-icons and run sha256sum -c SHA256SUMS.txt

Unpacked files:
  icon-192.png
  icon-512.png
  apple-touch-icon.png   (180x180)
  maskable-512.png       (artwork in the centre 80% safe zone)
  favicon-32.png
  favicon-16.png
  favicon.ico            (16 and 32)
  mint11_icon_A_ruby_stack.svg

PNGs are flattened onto #F8F1E4 so iPhone home-screen corners stay cream, not black.
See ICON_MSG.txt for the page and cache-bust steps.
