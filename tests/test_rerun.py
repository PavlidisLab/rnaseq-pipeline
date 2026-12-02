from unittest.mock import PropertyMock, patch

import luigi
import pytest
from bioluigi.tasks import multiqc

from rnaseq_pipeline.gemma import GemmaAssayType
from rnaseq_pipeline.tasks import SubmitBulkExperimentDataToGemma, SubmitExperimentDataToGemma, \
    SubmitExperimentReportToGemma, SubmitExperimentToGemma
from rnaseq_pipeline.utils import GenerateMultiQCReport, RerunnableTaskMixin

class Rerunnable(RerunnableTaskMixin, luigi.Task):
    """Its output may already exist, as for data already in Gemma."""
    path: str = luigi.Parameter()

    def run(self):
        with open(self.path, 'a') as f:
            f.write('ran\n')

    def output(self):
        return luigi.LocalTarget(self.path)

class RerunnableWithDynamicDependency(Rerunnable):
    """Like the report task: run() is a generator, restarted once what it yields is done."""

    def run(self):
        yield Rerunnable(path=self.path + '.dependency', rerun=self.rerun)
        super().run()

class Downstream(luigi.Task):
    path: str = luigi.Parameter()
    rerun: bool = luigi.BoolParameter(default=False, significant=False)

    def requires(self):
        return [Rerunnable(path=self.path + '.static', rerun=self.rerun),
                RerunnableWithDynamicDependency(path=self.path + '.dynamic', rerun=self.rerun)]

    def run(self):
        with self.output().open('w') as f:
            f.write('done\n')

    def output(self):
        return luigi.LocalTarget(self.path)

@pytest.mark.parametrize('workers', [1, 3])
def test_rerun_with_existing_outputs(tmp_path, workers):
    names = ['out.static', 'out.dynamic', 'out.dynamic.dependency']
    for name in names:
        (tmp_path / name).write_text('before\n')
    task = Downstream(path=str(tmp_path / 'out'), rerun=True)
    assert luigi.build([task], workers=workers, local_scheduler=True)
    assert task.complete()
    for name in names:
        assert (tmp_path / name).read_text() == 'before\nran\n', name

def test_without_rerun_nothing_runs_again(tmp_path):
    (tmp_path / 'x').write_text('before\n')
    assert Rerunnable(path=str(tmp_path / 'x')).complete()

def test_failed_run_is_not_complete(tmp_path):
    class Failing(Rerunnable):
        def run(self):
            raise RuntimeError('no')

    (tmp_path / 'x').write_text('before\n')
    task = Failing(path=str(tmp_path / 'x'), rerun=True)
    assert not luigi.build([task], workers=2, local_scheduler=True)
    assert not task.complete()

def test_forced_report_is_remembered(tmp_path):
    (tmp_path / 'multiqc_report.html').write_text('old')
    task = GenerateMultiQCReport(input_dirs=[str(tmp_path)], output_dir=str(tmp_path), force=True)
    assert not task.complete()
    task.trigger_event(luigi.Event.SUCCESS, task)
    assert task.complete()

@pytest.mark.parametrize('rerun', [False, True])
def test_rerun_reaches_data_submission(rerun):
    with patch.object(SubmitExperimentDataToGemma, 'assay_type', new_callable=PropertyMock,
                      return_value=GemmaAssayType.BULK_RNA_SEQ):
        data = SubmitExperimentDataToGemma(experiment_id='GSE1', rerun=rerun).requires()
    assert isinstance(data, SubmitBulkExperimentDataToGemma)
    assert data.rerun is rerun
    assert 'rerun' in dict(SubmitExperimentToGemma.get_params())

def test_forced_report_replaces_the_previous_one(tmp_path):
    output_dir = tmp_path / 'report'
    output_dir.mkdir()
    (output_dir / 'multiqc_report.html').write_text('old')
    task = GenerateMultiQCReport(input_dirs=[str(tmp_path)], output_dir=str(output_dir), force=True)
    with patch.object(multiqc.GenerateReport, 'run') as run:
        task.run()
    run.assert_called_once()
    assert not output_dir.exists()

@pytest.mark.parametrize('rerun', [False, True])
def test_report_submission_forces_only_on_rerun(rerun):
    task = SubmitExperimentReportToGemma(experiment_id='GSE1', rerun=rerun)
    with patch.object(SubmitExperimentReportToGemma, 'input', return_value=luigi.LocalTarget('/x/multiqc_report.html')):
        args = task.subcommand_args()
    assert ('-force' in args) is rerun
    assert args[-1] == '/x/multiqc_report.html'
