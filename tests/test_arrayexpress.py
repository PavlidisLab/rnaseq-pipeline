from urllib.error import HTTPError, URLError

import pytest

from rnaseq_pipeline.sources.arrayexpress import DownloadArrayExpressExperiment

def test():
    """Reads a real SDRF file from EBI; skipped when EBI cannot be reached, since that says nothing about the code."""
    task = DownloadArrayExpressExperiment(experiment_id='E-MTAB-13839')
    try:
        for download_sample_task in task.run():
            print(download_sample_task)
    except HTTPError:
        raise  # the server answered: a wrong or moved URL is a real failure
    except URLError as e:
        pytest.skip(f'EBI unreachable: {e.reason}')
