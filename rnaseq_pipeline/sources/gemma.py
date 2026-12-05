import gzip
import logging
import os
import re
from os.path import join

import luigi
from luigi.task import flatten
from bioluigi.tasks.utils import DynamicTaskWithOutputMixin, DynamicWrapperTask

from .geo import DownloadGeoSample
from .sra import DownloadSraExperiment
from ..config import Config
from ..gemma import gemma_api

logger = logging.getLogger(__name__)

cfg = Config()

def sra_experiments_of_sample(sample):
    """
    SRX accessions of a Gemma sample that is not a GEO sample, for studies
    created from an SRA BioProject (gemma-cli addSraData). Gemma lists such a
    sample under its BioSample accession and records the SRA experiments in the
    description, e.g. 'SRA experiments (runs): SRX35018882 (SRR40414702)'.
    """
    return list(dict.fromkeys(re.findall(r'\bSRX\d+\b', sample.get('description') or '')))

def sra_experiments_of(experiment_id, sample_id):
    """The SRX accessions behind the sample of a Gemma experiment named by its accession."""
    for sample in gemma_api.samples(experiment_id):
        if sample['accession']['accession'] == sample_id:
            srx = sra_experiments_of_sample(sample)
            if not srx:
                raise ValueError(f'{experiment_id}: sample {sample_id} lists no SRA experiment in its description.')
            return srx
    raise ValueError(f'{experiment_id}: no sample with accession {sample_id}.')

class DownloadSraBioSample(DynamicTaskWithOutputMixin, DynamicWrapperTask):
    """
    Download the SRA experiments of a Gemma sample that is named by its BioSample accession.

    The BioSample accession is the sample name, because it is the accession of the Gemma bioassay and
    the quantification is matched to the bioassays by it.
    """
    experiment_id: str = luigi.Parameter()
    biosample: str = luigi.Parameter()
    srx = luigi.ListParameter(description='SRA experiment accessions of the sample')

    @property
    def sample_id(self):
        return self.biosample

    @property
    def platform(self):
        return DownloadSraExperiment(self.srx[0], metadata=dict(experiment_id=self.experiment_id,
                                                                sample_id=self.biosample)).platform

    def run(self):
        yield [DownloadSraExperiment(x, metadata=dict(experiment_id=self.experiment_id, sample_id=self.biosample))
               for x in self.srx]

class DownloadGemmaExperiment(DynamicTaskWithOutputMixin, DynamicWrapperTask):
    """
    Download an experiment described by a Gemma dataset using the REST API.

    Gemma itself does not retain raw data, so this task delegates the work to
    other sources.
    """
    experiment_id: str = luigi.Parameter()

    def run(self):
        data = gemma_api.samples(self.experiment_id)
        download_sample_tasks = []
        for sample in data:
            accession = sample['accession']['accession']
            external_database = sample['accession']['externalDatabase']['name']
            if external_database == 'GEO':
                download_sample_tasks.append(
                    DownloadGeoSample(accession, metadata=dict(experiment_id=self.experiment_id, sample_id=accession)))
            elif external_database == 'BioSample':
                # SRA-only study: download the SRA experiments, keep the BioSample accession as the sample name
                srx = sra_experiments_of_sample(sample)
                if not srx:
                    logger.warning('%s: BioSample %s lists no SRA experiment.', self.experiment_id, accession)
                    continue
                download_sample_tasks.append(DownloadSraBioSample(self.experiment_id, accession, srx))
            elif external_database == 'SRA':
                download_sample_tasks.append(DownloadSraExperiment(accession,
                                                                   metadata=dict(experiment_id=self.experiment_id,
                                                                                 sample_id=accession)))
            else:
                logger.warning('Downloading %s from %s is not supported.', accession, external_database)
                continue
        yield download_sample_tasks


class ExtractGemmaBatchInfo(luigi.Task):
    """
    Extract the batch information of an SRA-only experiment (gemma-cli addSraData) from the headers of the FASTQs
    that were already downloaded for it. Samples are named by their BioSample accession, as in Gemma.
    """
    experiment_id: str = luigi.Parameter()

    def requires(self):
        return DownloadGemmaExperiment(self.experiment_id)

    def run(self):
        samples = next(self.requires().run())
        with self.output().open('w') as info_out:
            for sample in samples:
                if len(sample.output()) == 0:
                    logger.warning('Sample %s has no FASTQs from which batch information can be extracted.',
                                   sample.sample_id)
                    continue
                srx_uri = 'https://www.ncbi.nlm.nih.gov/sra?term={}'.format(sample.srx[0])
                for run in flatten(sample.output()):
                    for fastq in run.files:
                        # strip the two extensions (.fastq.gz)
                        fastq_name, _ = os.path.splitext(fastq)
                        fastq_name, _ = os.path.splitext(fastq_name)
                        with gzip.open(fastq, 'rt') as f:
                            fastq_header = f.readline().rstrip()
                        info_out.write('\t'.join([sample.sample_id, os.path.basename(fastq_name), 'ILLUMINA',
                                                   srx_uri, fastq_header]) + '\n')

    def output(self):
        # where Gemma's fillBatchInfo looks for it, as for GEO series: <accession>.fastq-headers-table.txt
        return luigi.LocalTarget(
            join(cfg.OUTPUT_DIR, cfg.BATCHINFODIR, '{}.fastq-headers-table.txt'.format(self.experiment_id)))
