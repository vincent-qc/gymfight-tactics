"""Exercise real CLI processes with temporary demonstration fixtures."""
from pathlib import Path
import signal
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

import numpy as np
import torch

from env.game.gym import TFTEnv
from . import cli
from .data import episode, save_episode
from .train import Policy, restore, save_checkpoint


class CliTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.init = self.root / 'init.pt'
        model = Policy(16, 1, 1, 24)
        opt = torch.optim.AdamW(model.parameters())
        save_checkpoint(self.init, model, opt)
        obs, _ = TFTEnv(domain_randomization=False).reset(seed=3)
        label = np.flatnonzero(obs['action_mask'])[0]
        for i, n in enumerate([14, 11, 7]):
            save_episode(self.root / f'{i}.npz', episode([obs]*n, [label]*n))
        self.cli = [sys.executable, '-B', '-m', 'agent', '--device', 'cpu', '--log-every', '1']
        self.train = [str(self.root), '--epochs', '2', '--steps', '2', '--batch-size', '2',
                      '--init', str(self.init), '--save-every', '4']

    def test_dagger_round_resume(self):
        from contextlib import redirect_stdout
        from io import StringIO
        from .test_agent import TwoSteps

        env = TwoSteps(TFTEnv(domain_randomization=False).reset(seed=4)[0])
        env.close = lambda: None
        expert = lambda obs: int(np.flatnonzero(obs['action_mask'])[0])
        output = self.root / 'dagger'

        def monitor_for(*args):
            with patch.object(sys, 'argv', ['agent', '--device', 'cpu', *map(str, args)]):
                options = cli.parse()
            controls = cli.Controls()
            controls.stdin = None
            return cli.Monitor(options, controls, *cli.setup(options))

        with patch('env.game.gym.TFTEnv', return_value=env), redirect_stdout(StringIO()), \
                patch.object(cli, 'import_module') as module:
            module.return_value.expert = expert
            m = monitor_for('--expert', 'fake:expert', '--explore', '0.4', '--betas', '1', '0',
                            '--init', self.init, '-o', output)
            original = m.decision

            def stop_in_second_game(n, matches):
                m.controls.stop = m.run['round'] == 1
                return original(n, matches)

            m.decision = stop_in_second_game
            cli.train(m)
            m.save('stopped')
            self.assertEqual(len(m.run['files']), 1)
            resumed = monitor_for('--resume', output)
            self.assertEqual(resumed.run['options']['explore'], .4)
            cli.train(resumed)
            self.assertEqual(len(resumed.run['files']), 2)
            self.assertEqual(resumed.run['decisions'], 6)

    def test_resize_legacy_partial_batch(self):
        with patch.object(sys, 'argv', ['agent', '--device', 'cpu', *self.train]):
            _, model, opt, run = cli.setup(cli.parse())
        run['options'].pop('activation_checkpointing')
        model.activation_checkpointing = False
        cli.fit(model, opt, run['files'], batch_size=2, steps=2,
                progress=run['pos'], after_step=lambda _: True)
        self.assertEqual(run['pos']['offset'], 2)
        path = self.root/'old.pt'
        run['rng'] = torch.get_rng_state()
        save_checkpoint(path, model, opt, run)
        with patch.object(sys, 'argv', ['agent', '--device', 'cpu', '--resume', str(path)]):
            _, model, opt, run = cli.setup(cli.parse())
        self.assertTrue(model.activation_checkpointing)
        self.assertEqual((run['options']['batch_size'], run['options']['steps']), (16, 8))
        with patch.object(sys, 'argv', ['agent', '--device', 'cpu', '--resume', str(path),
                                       '--batch-size', '1', '--steps', '3', '--no-activation-checkpointing']):
            _, model, opt, run = cli.setup(cli.parse())
        self.assertFalse(model.activation_checkpointing)
        cfg = run['options']
        history = cli.fit(model, opt, run['files'], batch_size=cfg['batch_size'], steps=cfg['steps'],
                          progress=run['pos'], epochs=2)
        self.assertEqual([v['decisions'] for v in history], [32, 32])

    def test_atomic_write(self):
        model, opt = restore(self.init)
        with patch('torch.save', side_effect=OSError('interrupted')):
            with self.assertRaises(OSError):
                save_checkpoint(self.init, model, opt)
        restore(self.init)

    def test_stop_interrupt_and_resume(self):
        def run(*args):
            return subprocess.run(self.cli + list(args), text=True, capture_output=True,
                                  timeout=90, check=True).stdout

        reference = self.root / 'reference'
        logs = run(*self.train, '-o', reference)
        self.assertIn('update 4 | training', logs)
        self.assertIn('accuracy ', logs)
        expected, _, state = restore(reference / 'latest.pt', with_run=True)
        self.assertEqual(state['decisions'], 64)
        for method in ('stop', 'sigint'):
            with self.subTest(method=method):
                folder = self.root / method
                with subprocess.Popen(self.cli + self.train + ['-o', folder],
                                      stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True) as proc:
                    for line in proc.stdout:
                        if line.startswith('update 1 |'):
                            if method == 'stop':
                                proc.stdin.write('stop\n')
                                proc.stdin.flush()
                            else:
                                proc.send_signal(signal.SIGINT)
                            break
                    remaining, _ = proc.communicate(timeout=90)
                    self.assertEqual(proc.returncode, 0)
                    self.assertIn('| stopped', remaining)
                _, _, partial = restore(folder / 'latest.pt', with_run=True)
                self.assertGreater(partial['updates'], 0)
                self.assertLess(partial['updates'], state['updates'])
                self.assertIn('| complete', run('--resume', folder))
                model, opt, final = restore(folder / 'latest.pt', with_run=True)
                self.assertEqual(final['updates'], state['updates'])
                self.assertEqual(final['decisions'], 64)
                self.assertEqual(next(iter(opt.state.values()))['step'].item(), state['updates'])
                for p, q in zip(model.parameters(), expected.parameters()):
                    self.assertTrue(torch.equal(p, q))


if __name__ == '__main__':
    unittest.main()
