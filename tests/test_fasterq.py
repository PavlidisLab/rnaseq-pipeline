import os
import subprocess

from rnaseq_pipeline.sources import sra

def test_fasterq_dump_script_compresses_and_cleans_up(tmp_path):
    fake = tmp_path / 'fasterq-dump'
    fake.write_text('#!/bin/bash\nwhile [ $# -gt 1 ]; do [ "$1" = --outdir ] && out=$2; shift; done\n'
                    'echo @r1 > "$out/SRR1_1.fastq"\necho @r2 > "$out/SRR1_2.fastq"\n')
    fake.chmod(0o755)
    out = tmp_path / 'out'
    subprocess.run(['bash', '-c', sra._FASTERQ_DUMP_SCRIPT, 'x', str(fake), _pigz(tmp_path), 'SRR1.sra', str(out), '2'], check=True)
    assert sorted(os.listdir(out)) == ['SRR1_1.fastq.gz', 'SRR1_2.fastq.gz']

def _pigz(tmp_path):
    p = tmp_path / 'pigz'
    p.write_text('#!/bin/bash\nshift 2\ngzip "$@"\n')
    p.chmod(0o755)
    return str(p)

def test_fasterq_dump_args():
    task = sra.FasterqDump(input_file='/x/SRR1.sra', output_dir='/y', cpus=4, metadata={})
    args = task.program_args()
    assert args[-3:] == ['/x/SRR1.sra', '/y', '4']
    assert task.resources['fastq_dump_jobs'] == 1
