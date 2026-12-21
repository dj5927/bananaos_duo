#!/usr/bin/env python3
"""Pin release logic facts before building the synthetic owner protocol fixture."""
from pathlib import Path
import sys

main, lease = (Path(p).read_text() for p in sys.argv[1:])
launch = main[main.index('auto runGame ='):main.index('const double ended = nowMs();')]
release = main[main.index('const double ended = nowMs();'):main.index('const double opened = nowMs();', main.index('const double ended = nowMs();'))]


def ordered(code, *parts):
    cursor = 0
    for part in parts:
        try:
            cursor = code.index(part, cursor) + len(part)
        except ValueError as e:
            raise SystemExit(f'held display audit: stock source seam changed: {part!r}') from e


ordered(lease, 'uint32_t objs[4] = { p[s].conn, p[s].crtc, plane, over }',
        'drmModeCreateLease(fd, objs, over ? 4 : 3, 0, &lessee)',
        'drmModeCreateLease(fd, objs, 3, 0, &lessee)', 'leased = s')
ordered(launch, 'bool panel = ra && settings["retroarch_panel"] != "off" && disp.isOpen()',
        'gameScreen = launchBoard == "duolite" ? 0', 'leaseFd = disp.lease(gameScreen)',
        'if (!panel)', 'disp.close()', 'pid_t pid = fork()',
        'if (pid != 0 && leaseFd >= 0) { ::close(leaseFd); leaseFd = -1; }',
        'setenv("BANANA_DRM_LEASE_FD"', 'if (ndsPage)', 'setenv(BOVL_ENV')
ordered(release, 'if (panel)', 'input.close()', 'disp.close()', 'disp.open(o.top, err)', 'disp.blank()')
print('Exact alpha.65 stock: one-panel lease; Duo targets upper; BOVL exported only for NDS page; owner close/reopen/blank on game exit.')
