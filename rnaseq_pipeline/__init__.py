import luigi

from rnaseq_pipeline import redact

# before any task can fail and report its environment
redact.install()

luigi.auto_namespace(scope=__name__)

from rnaseq_pipeline.tasks import *
from rnaseq_pipeline.sources.sra import *

