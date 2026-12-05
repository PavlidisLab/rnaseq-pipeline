from typing import Optional

import luigi

# see luigi.cfg for details
class Config(luigi.Config):
    @classmethod
    def get_task_family(cls):
        return 'rnaseq_pipeline'

    OUTPUT_DIR: str = luigi.Parameter(default='pipeline-output')

    GENOMES: str = luigi.Parameter(default='genomes')
    REFERENCES: str = luigi.Parameter(default='references')
    SINGLE_CELL_REFERENCES: str = luigi.Parameter(default='references-single-cell')
    METADATA: str = luigi.Parameter(default='metadata')
    DATA: str = luigi.Parameter(default='data')
    DATAQCDIR: str = luigi.Parameter(default='data-qc')
    ALIGNDIR: str = luigi.Parameter(default='aligned')
    QUANTDIR: str = luigi.Parameter(default='quantified')
    QUANT_SINGLE_CELL_DIR: str = luigi.Parameter(default='quantified-single-cell')
    BATCHINFODIR: str = luigi.Parameter(default='batch-info')

    RSEM_DIR: str = luigi.Parameter(default='contrib/RSEM')

    rsem_calculate_expression_bin: str = luigi.Parameter(default='contrib/RSEM/rsem-calculate-expression')

    # FASTQ extraction from SRA archives: 'fastq-dump' (single-threaded, compresses as it goes) or 'fasterq-dump'
    # (multi-threaded, writes uncompressed files and compresses them afterwards with pigz; much more I/O, so it can be
    # far slower when OUTPUT_DIR is on a busy shared filesystem)
    FASTQ_EXTRACTOR: str = luigi.ChoiceParameter(default='fastq-dump', choices=['fasterq-dump', 'fastq-dump'])
    fasterq_dump_bin: str = luigi.Parameter(default='fasterq-dump')
    pigz_bin: str = luigi.Parameter(default='pigz')
    FASTERQ_DUMP_CPUS: int = luigi.IntParameter(default=8)
    FASTERQ_DUMP_MEMORY: float = luigi.FloatParameter(default=16, description='GB')

    SLACK_WEBHOOK_URL: Optional[str] = luigi.OptionalParameter(default=None)
