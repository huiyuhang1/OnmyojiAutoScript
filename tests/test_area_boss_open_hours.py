from datetime import datetime
from types import SimpleNamespace

import pytest

from module.exception import TaskEnd
from tasks.AreaBoss.script_task import ScriptTask
from tasks.GameUi.page import page_area_boss


class _StopAfterEntry(Exception):
    pass


def _make_fake_datetime(fixed_now: datetime):
    class FakeDateTime:
        @classmethod
        def now(cls):
            return fixed_now

    return FakeDateTime


def _make_task(lock_team_enable: bool = True):
    calls = []

    def record_and_stop(page):
        calls.append(('goto_page', page))
        raise _StopAfterEntry

    task = SimpleNamespace(
        config=SimpleNamespace(
            area_boss=SimpleNamespace(
                general_battle=SimpleNamespace(lock_team_enable=lock_team_enable),
                switch_soul=SimpleNamespace(enable=False, enable_switch_by_name=False),
                boss=SimpleNamespace(),
            )
        ),
        set_next_run=lambda **kwargs: calls.append(('set_next_run', kwargs)),
        goto_page=record_and_stop,
        run_switch_soul=lambda *args: calls.append(('run_switch_soul', args)),
        run_switch_soul_by_name=lambda *args: calls.append(('run_switch_soul_by_name', args)),
    )
    return task, calls


@pytest.mark.parametrize('fixed_now,expected_target', [
    (datetime(2026, 12, 11, 0, 0, 0), datetime(2026, 12, 11, 6, 0, 0)),
    (datetime(2026, 12, 11, 0, 20, 22), datetime(2026, 12, 11, 6, 0, 0)),
    (datetime(2026, 12, 11, 5, 59, 59), datetime(2026, 12, 11, 6, 0, 0)),
])
def test_area_boss_delays_to_6am_during_closed_hours(monkeypatch, fixed_now, expected_target):
    monkeypatch.setattr('tasks.AreaBoss.script_task.datetime', _make_fake_datetime(fixed_now))
    task, calls = _make_task(lock_team_enable=True)

    with pytest.raises(TaskEnd):
        ScriptTask.run(task)

    assert calls == [
        ('set_next_run', {'task': 'AreaBoss', 'target': expected_target, 'server': False}),
    ]
    assert task.config.area_boss.general_battle.lock_team_enable is True


@pytest.mark.parametrize('fixed_now', [
    datetime(2026, 12, 11, 6, 0, 0),
    datetime(2026, 12, 11, 12, 0, 0),
    datetime(2026, 12, 11, 23, 59, 59),
])
def test_area_boss_runs_normally_after_6am(monkeypatch, fixed_now):
    monkeypatch.setattr('tasks.AreaBoss.script_task.datetime', _make_fake_datetime(fixed_now))
    task, calls = _make_task(lock_team_enable=True)

    with pytest.raises(_StopAfterEntry):
        ScriptTask.run(task)

    assert task.config.area_boss.general_battle.lock_team_enable is False
    assert calls == [('goto_page', page_area_boss)]


def test_nearest_future_keeps_6am_target_in_closed_hours(monkeypatch):
    import module.config.utils as config_utils

    monkeypatch.setattr(config_utils, 'datetime', _make_fake_datetime(datetime(2026, 12, 11, 0, 20, 22)))
    target = datetime(2026, 12, 11, 6, 0, 0)
    assert config_utils.nearest_future([target]) == target
