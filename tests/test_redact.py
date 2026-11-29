import luigi
import pytest
from luigi.contrib.external_program import ExternalProgramRunError, ExternalProgramTask

import rnaseq_pipeline  # installs the redaction
from rnaseq_pipeline.redact import REDACTED, install, redact_environment

def test_redact_environment():
    env = redact_environment({'GEMMA_PASSWORD': 'hunter2hunter2', 'GEMMA_PASSWORD_CMD': 'echo hunter2hunter2',
                              'SLACK_WEBHOOK_URL': 'https://example.org/x', 'OPENAI_API_KEY': 'abc',
                              'JAVA_OPTS': '-Xmx45g -Dgemma.password=hunter2hunter2 -Dfoo=bar',
                              'GEMMA_USERNAME': 'someone', 'PATH': '/usr/bin'})
    assert 'hunter2' not in str(env)
    assert env['SLACK_WEBHOOK_URL'] == env['OPENAI_API_KEY'] == REDACTED
    assert env['JAVA_OPTS'] == f'-Xmx45g -Dgemma.password={REDACTED} -Dfoo=bar'
    assert env['GEMMA_USERNAME'] == 'someone'
    assert env['PATH'] == '/usr/bin'

def test_error_report_has_no_secret():
    install()  # a second call must not wrap twice
    env = {'GEMMA_PASSWORD': 'hunter2hunter2', 'PATH': '/usr/bin'}
    error = ExternalProgramRunError('Program failed', ('cli',), env=env, stdout='using hunter2hunter2', stderr=None)
    assert 'hunter2' not in str(error)
    assert 'hunter2' not in repr(error)
    assert '/usr/bin' in str(error)
    assert env['GEMMA_PASSWORD'] == 'hunter2hunter2', 'the environment given to the program is left alone'

def test_failing_task(monkeypatch):
    monkeypatch.setenv('GEMMA_PASSWORD', 'hunter2hunter2')

    class FailingTask(ExternalProgramTask):
        def program_args(self):
            return ['sh', '-c', 'echo "$GEMMA_PASSWORD" >&2; exit 1']

    with pytest.raises(ExternalProgramRunError) as e:
        FailingTask().run()
    assert 'hunter2' not in str(e.value)
    assert REDACTED in str(e.value)
