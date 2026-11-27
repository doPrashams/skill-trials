"""Jobs a skill version can be trialled on."""

from trials.jobs.cleanup import CleanupJob
from trials.jobs.migrate import MigrateJob

_JOBS = {"migrate": MigrateJob(), "cleanup": CleanupJob()}


def get_job(name: str = "migrate"):
    return _JOBS[name]
