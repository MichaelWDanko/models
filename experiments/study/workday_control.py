"""Run the portable two-hour Gemma control without changing the Cove checkout."""
import argparse
import json
from pathlib import Path
import subprocess as sp
import sys
import tempfile

from experiments.agents import cove_catalog

REVISION = 'c613d14d3f60020c860dbffee959e93a25e3650d'
ROOT = Path(__file__).resolve().parents[2]


def catalog(repo, root):
    """Read just the three schema inputs and apply the original digest checks."""
    for name in cove_catalog.PINNED:
        folder = 'Models' if name == 'MailRuleModel.swift' else 'MCP'
        source = Path('Sources/CoveMail') / folder / name
        target = root / source
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(sp.check_output(['git', '-C', str(repo), 'show', f'{REVISION}:{source}']))
    path = root / 'catalog.json'
    sp.run([sys.executable, '-B', '-m', 'experiments.agents.cove_catalog', str(root), str(path)], check=True,
           cwd=ROOT, stdout=sp.DEVNULL)
    return path


def run(repo, output):
    if output.parent.resolve() != Path('/private/tmp') or not output.name.startswith('hermes-workday-'):
        raise ValueError('use a new private /private/tmp/hermes-workday-* directory')
    output.mkdir(mode=0o700)
    with tempfile.TemporaryDirectory(dir='/private/tmp') as root:
        path = catalog(repo, Path(root))
        command = [sys.executable, '-B', '-m', 'experiments.runtime.checkpoints', '4', '--ctx', '65536', '--q8',
                   '--cpu-moe', '12', '--no-repack', '--ram', '1024', '--mail', str(path),
                   '--direct-tools', '--seed', '719', '--endurance', '--stable-home', '--mixed-mail']
        evidence = output / 'control.jsonl'
        with evidence.open('x') as stream:
            sp.run(command, cwd=ROOT, stdout=stream, check=True)
    records = [json.loads(line) for line in evidence.read_text().splitlines()]
    checks = [r for r in records if 'ok' in r]
    elapsed, = [r['completed_minutes'] for r in records if 'completed_minutes' in r]
    last = records[-1]
    if elapsed < 120 or last['stop'] or last['resource']['peak_mask'] != 1 or last['resource']['swapout_MiB']:
        raise RuntimeError('incomplete control or failed resource check')
    print(json.dumps(dict(minutes=elapsed, checks=len(checks), ok=sum(r['ok'] for r in checks),
                          resources=last['resource'])))


if __name__ == '__main__':
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument('--repo', type=Path, default=Path.home()/'Projects/cove-mail')
    cli.add_argument('--output', type=Path, required=True)
    args = cli.parse_args()
    run(args.repo, args.output)
