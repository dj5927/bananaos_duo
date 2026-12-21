#!/usr/bin/env python3
"""Do not attempt a Rockchip GPU session on Duo, including migrated cards."""
import io
import sys
from pathlib import Path
import tempfile

root = Path(__file__).resolve().parents[1] / 'rootfs/usr/libexec/banana'
sys.path.insert(0, str(root))
from port_gpu import PortGPU, driver_for

with tempfile.TemporaryDirectory() as temp:
    base = Path(temp)
    data = base/'data'
    settings = data/'banana'
    settings.mkdir(parents=True)
    board = base/'board'
    app = 'ports/한국어 Demo.sh'
    (settings/'emulator-defaults.conf').write_text('ports.gpu_driver=mali\n')
    (settings/'rpg-per-game.conf').write_text(f'{app.encode().hex()}.gpu_driver=mali\n')
    run = base/'run'
    modules = base/'modules'
    modules.mkdir()
    (modules/'mali_kbase').mkdir()

    def forbidden(*_):
        raise AssertionError('Duo must never enter the Rockchip GPU transaction')

    for manager in [False, True]:
        board.write_text('duolite\n')
        log = []
        gpu = PortGPU(data, app, log.append, io.BytesIO(), manager,
                      run_dir=run, session_factory=forbidden, modules=modules, board_file=board)
        args = {'SDL_VIDEODRIVER': 'offscreen', 'EGL_PLATFORM': 'surfaceless',
                'LD_LIBRARY_PATH': '/usr/lib/banana/ports/lib',
                'BANANA_PORT_GPU_LIB': '/unrelated/rgds'}
        env = gpu.start(args)
        assert env == {k: v for k, v in args.items() if k != 'BANANA_PORT_GPU_LIB'} | {
            'BANANA_PORT_GPU_DRIVER': 'freedreno'}
        assert log == ['graphics driver=freedreno (Duo Lite)']
        assert 'BANANA_PORT_GPU_DRIVER' not in args
        assert gpu.fd is None and gpu.lib is None and gpu.session is None
        gpu.close()
        assert not run.exists()
        assert sorted(m.name for m in modules.iterdir()) == ['mali_kbase']

    board.write_text('rgds-plus\n')
    assert driver_for(data, app, board_file=board) == 'mali'
    assert driver_for(data, app, manager=True, board_file=board) == 'panfrost'
print('PASS Duo manager and port use native Freedreno despite old Mali preferences; RG behavior unchanged')
