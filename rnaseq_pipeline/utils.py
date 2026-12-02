import logging
import multiprocessing
import os
import shutil

import luigi
from bioluigi.tasks import multiqc
from luigi.task import flatten_output

logger = logging.getLogger(__name__)

def max_retry(count):
    """
    Set the maximum number of time a task can be retried before being disabled
    as per Luigi retry policy.
    """

    def wrapper(cls):
        cls.retry_count = count
        return cls

    return wrapper

no_retry = max_retry(0)

class ProcessSharedFlag:
    """
    A boolean that stays visible between the processes of a Luigi worker.

    With more than one worker, each task runs in a forked process, so setting an ordinary attribute there is lost when
    the process exits. The flag must be created before the fork, i.e. when the task is instantiated.
    """

    def __init__(self):
        self._value = multiprocessing.RawValue('b', 0)

    def set(self):
        self._value.value = 1

    def __bool__(self):
        return bool(self._value.value)

class RerunnableTaskMixin(luigi.Task):
    """
    Mixin for a task that can be rerun regardless of its completion status.

    A task to be rerun is considered incomplete until it has run successfully once.
    """
    rerun: bool = luigi.BoolParameter(default=False, positional=False, significant=False)

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self._has_rerun = ProcessSharedFlag()

    def complete(self):
        return (not self.rerun or bool(self._has_rerun)) and super().complete()

# An event is used rather than run() because subclasses override run(), and a generator-based run() returns several times
# before the task is done.
@RerunnableTaskMixin.event_handler(luigi.Event.SUCCESS)
def _mark_as_rerun(task):
    task._has_rerun.set()

class GenerateMultiQCReport(multiqc.GenerateReport):
    """
    A MultiQC report whose forced run is remembered across worker processes.

    The parent class only remembers it in the process that ran the task, so with several workers a task yielding a forced
    report would find it incomplete every time and yield it again.
    """

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self._has_run = ProcessSharedFlag()

    def complete(self):
        if self._has_run:
            self._did_run = True
        return super().complete()

    def run(self):
        # The report is written to a temporary directory that is then renamed, which fails if the previous report is
        # still there.
        if self.force and os.path.isdir(self.output_dir):
            shutil.rmtree(self.output_dir)
        return super().run()

@GenerateMultiQCReport.event_handler(luigi.Event.SUCCESS)
def _mark_report_as_run(task):
    task._has_run.set()

def remove_task_output(task):
    logger.info('Cleaning up %s...', repr(task))
    for out in flatten_output(task):
        if hasattr(out, 'remove') and out.exists():
            try:
                out.remove()
                logger.info('Removed %s.', repr(out))
            except:
                logger.exception('Failed to remove %s.', repr(out))
