"""
Keep secrets out of error reports.

When an external program fails, Luigi puts its whole environment in the :class:`ExternalProgramRunError`, which ends up
in the logs, in notifications and on the central scheduler. That includes ``GEMMA_PASSWORD`` and anything else secret
the submitter had exported. Importing :mod:`rnaseq_pipeline` replaces those values before the error is built. This covers
every task that raises that exception, including the ones from bioluigi.
"""
import functools
import re

from luigi.contrib.external_program import ExternalProgramRunError

REDACTED = '<redacted>'

_SECRET_NAME = re.compile(r'PASSWORD|PASSWD|SECRET|TOKEN|API_?KEY|PRIVATE_?KEY|CREDENTIAL|WEBHOOK', re.IGNORECASE)

# secrets passed inside another variable, such as -Dsomething.password=... in JAVA_OPTS
_SECRET_ASSIGNMENT = re.compile(r'((?:password|passwd|secret|token|api_?key)[\w.]*=)[^\s\'"&]+', re.IGNORECASE)

# shorter values are not searched for in the program output: replacing them would mangle unrelated text
_MIN_SEARCHABLE_LENGTH = 6

def redact_environment(env):
    """Return a copy of an environment with secret values replaced."""
    return {k: REDACTED if _SECRET_NAME.search(k) else _SECRET_ASSIGNMENT.sub(r'\1' + REDACTED, str(v))
            for k, v in env.items()}

def redact_text(text, env):
    """Remove secret values of the environment from a program output."""
    if not isinstance(text, str):
        return text
    secrets = sorted((str(v) for k, v in env.items() if _SECRET_NAME.search(k)), key=len, reverse=True)
    for secret in secrets:
        if len(secret) >= _MIN_SEARCHABLE_LENGTH:
            text = text.replace(secret, REDACTED)
    return _SECRET_ASSIGNMENT.sub(r'\1' + REDACTED, text)

def install():
    """Make :class:`ExternalProgramRunError` redact what it is given. Safe to call more than once."""
    original = ExternalProgramRunError.__init__
    if getattr(original, '_redacts_secrets', False):
        return

    @functools.wraps(original)
    def __init__(self, message, args, env=None, stdout=None, stderr=None):
        if env:
            stdout = redact_text(stdout, env)
            stderr = redact_text(stderr, env)
            env = redact_environment(env)
        original(self, message, args, env=env, stdout=stdout, stderr=stderr)

    __init__._redacts_secrets = True
    ExternalProgramRunError.__init__ = __init__
