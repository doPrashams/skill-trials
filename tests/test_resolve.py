import pytest

from trials.resolve import resolve


class Disabled:
    enabled = False
    value = "v1"


class Enabled:
    enabled = True
    value = "v2"
    variant = "v2"
    experiment = None


class Fake:
    def __init__(self, flag=None, error=None):
        self.flag = flag
        self.error = error

    def get_experiment_flag(self, name, identifier):
        if self.error:
            raise self.error
        return self.flag


def test_disabled_exits_3():
    with pytest.raises(SystemExit) as caught:
        resolve("demo", client=Fake(Disabled()))
    assert caught.value.code == 3


def test_unreachable_exits_4():
    with pytest.raises(SystemExit) as caught:
        resolve("demo", client=Fake(error=ConnectionError("down")))
    assert caught.value.code == 4


def test_prints_version(capsys):
    assert resolve("demo", client=Fake(Enabled())) == "v2"
    assert capsys.readouterr().out.strip() == "v2"
