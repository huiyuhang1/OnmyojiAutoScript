from types import SimpleNamespace

import pytest

from module.exception import GameStuckError
from tasks.Component.GeneralBattle.general_battle import GeneralBattle
from tasks.Component.GeneralBattle.config_general_battle import GeneralBattleConfig
from tasks.DemonEncounter.script_task import ScriptTask


@pytest.mark.parametrize('battle_frame', [1, 2, 3, 4])
def test_preset_stops_when_battle_starts_at_any_stage(monkeypatch, battle_frame):
    frames, clicks = [], []
    monkeypatch.setattr('tasks.Component.GeneralBattle.general_battle.time.sleep', lambda _: None)
    monkeypatch.setattr('tasks.Component.GeneralBattle.general_battle.get_color', lambda *args: (0, 0, 0))
    task = SimpleNamespace(device=SimpleNamespace(image=None))
    for name in ['I_PRESET_ENSURE', 'I_PRESENT_LESS_THAN_5', 'I_PRESET',
                 'I_PRESET_WIT_NUMBER', 'O_PRESET', 'O_PRESET_FULL']:
        setattr(task, name, name)
    task.C_PRESET_GROUP_1 = SimpleNamespace(roi_back=(0, 0, 5, 5))
    task.C_PRESET_TEAM_1 = SimpleNamespace(roi_back=(0, 0, 5, 5))
    task.screenshot = lambda: frames.append(1)
    task.is_in_real_battle = lambda _: len(frames) >= battle_frame
    task.appear = lambda target: target == task.I_PRESET_ENSURE
    task.wait_until_appear = lambda *args, **kwargs: None
    def click(target, **kwargs):
        assert len(frames) < battle_frame
        clicks.append(target)
    task.click = click
    assert GeneralBattle.switch_preset_team(task, True) is False
    assert len(frames) == battle_frame


def test_missing_preset_does_not_wait_forever(monkeypatch):
    class Deadline:
        def __init__(self, *args):
            self.calls = 0
        def start(self):
            return self
        def reached(self):
            self.calls += 1
            return self.calls > 3
    monkeypatch.setattr('tasks.Component.GeneralBattle.general_battle.Timer', Deadline)
    saved = []
    task = SimpleNamespace(
        screenshot=lambda: None, is_in_real_battle=lambda _: False,
        appear=lambda *args: False, appear_then_click=lambda *args, **kwargs: False,
        ocr_appear=lambda *args: False, save_image=lambda: saved.append(True),
    )
    for name in ['I_PRESET_ENSURE', 'I_PRESENT_LESS_THAN_5', 'I_PRESET',
                 'I_PRESET_WIT_NUMBER', 'O_PRESET', 'O_PRESET_FULL']:
        setattr(task, name, name)
    with pytest.raises(GameStuckError, match='Preset selection timed out'):
        GeneralBattle.switch_preset_team(task, True)
    assert saved == [True]


def test_battle_before_does_not_open_buff_after_auto_start():
    started = []
    task = SimpleNamespace(
        current_count=1, screenshot=lambda: None,
        is_in_real_battle=lambda _: bool(started), is_in_prepare=lambda _: True,
        appear_then_click=lambda *args, **kwargs: False,
        I_DISABLE_7DAYS_DIFF_SOUL=None, I_CONFIRM_CLOSE_DIFF_SOUL=None,
        switch_preset_team=lambda *args: started.append(True),
    )
    assert GeneralBattle.battle_before(task, None, GeneralBattleConfig(preset_enable=True)) is True


@pytest.mark.parametrize('scenes', [
    ['gather', 'gather', 'prepare', 'prepare', 'done'],
    ['gather', 'battle', 'done'],
    ['prepare', 'done'],
    ['battle', 'done'],
    ['reward', 'done'],
])
def test_boss_retries_keep_preset_and_take_over_started_battle(monkeypatch, scenes):
    monkeypatch.setattr('tasks.DemonEncounter.script_task.sleep', lambda _: None)
    original = object()
    task = SimpleNamespace(device=SimpleNamespace(stuck_timer_long=original), current_count=9)
    task.device.stuck_record_clear = lambda: None
    task.device.stuck_record_add = lambda _: None
    for name in ['I_BOSS_DONE_CHECK', 'I_PREPARE_HIGHLIGHT', 'I_BOSS_GATHER',
                 'I_BOSS_WAIT', 'I_DE_WIN', 'I_WIN', 'I_FALSE', 'I_REWARD']:
        setattr(task, name, name)
    sequence = iter(scenes)
    task.screenshot = lambda: setattr(task, 'scene', next(sequence))
    task.appear = lambda target: target == {
        'prepare': task.I_PREPARE_HIGHLIGHT,
        'gather': task.I_BOSS_GATHER,
        'reward': task.I_REWARD,
        'done': task.I_BOSS_DONE_CHECK,
    }.get(task.scene)
    task.is_in_real_battle = lambda _: task.scene == 'battle'
    config = GeneralBattleConfig(preset_enable=True, preset_group=7, preset_team=1)
    calls = []
    waits = []
    switches = []
    def switch_boss_preset(selected_config):
        assert task.scene == 'gather'
        switches.append((True, selected_config.preset_group, selected_config.preset_team))
        return True
    task._switch_boss_preset = switch_boss_preset
    def run_general_battle(config):
        if task.scene == 'prepare':
            assert task.current_count == 0
        calls.append(config)
        task.current_count += 1
    task.run_general_battle = run_general_battle
    task.battle_wait = lambda **kwargs: waits.append(kwargs)
    ScriptTask._run_boss_battle(task, config)
    assert len(calls) == sum(scene in ('prepare', 'battle') for scene in scenes)
    assert waits == ([{'random_click_swipt_enable': False}] if 'reward' in scenes else [])
    assert all(not item.preset_enable and item.preset_group == 7 and item.preset_team == 1 for item in calls)
    assert switches == ([(True, 7, 1)] if 'gather' in scenes else [])
    assert config.preset_enable is True
    assert task.device.stuck_timer_long is original


def test_boss_restores_watchdog_on_failure():
    original = object()
    def screenshot():
        raise GameStuckError('test failure')
    task = SimpleNamespace(device=SimpleNamespace(stuck_timer_long=original), screenshot=screenshot)
    with pytest.raises(GameStuckError):
        ScriptTask._run_boss_battle(task, GeneralBattleConfig())
    assert task.device.stuck_timer_long is original


def boss_preset_task(monkeypatch, scenes):
    monkeypatch.setattr('tasks.DemonEncounter.script_task.sleep', lambda _: None)
    class Deadline:
        def __init__(self, *args):
            self.calls = 0
        def start(self):
            return self
        def reached(self):
            self.calls += 1
            return self.calls > 6
    monkeypatch.setattr('tasks.DemonEncounter.script_task.Timer', Deadline)
    task = SimpleNamespace()
    for name in ['I_BOSS_DONE_CHECK', 'I_PRESET_ENSURE', 'I_PRESENT_LESS_THAN_5',
                 'I_BOSS_GATHER', 'O_BOSS_PRESET_ENTRY', 'O_PRESET_FULL', 'I_UI_BACK_BLUE',
                 'O_BOSS_PRESET_AUTO_RETURN', 'I_PREPARE_HIGHLIGHT',
                 'I_DE_WIN', 'I_WIN', 'I_FALSE', 'I_REWARD']:
        setattr(task, name, name)
    frames, clicks, selections = [], [], []
    def screenshot():
        task.scene = scenes[min(len(frames), len(scenes) - 1)]
        frames.append(task.scene)
    task.screenshot = screenshot
    task.appear = lambda target: target == {
        'gather': task.I_BOSS_GATHER, 'window': task.I_PRESET_ENSURE,
        'done': task.I_BOSS_DONE_CHECK,
        'prepare': task.I_PREPARE_HIGHLIGHT, 'reward': task.I_REWARD,
    }.get(task.scene)
    task.is_in_real_battle = lambda _: task.scene == 'battle'
    task.ocr_appear = lambda target: target == task.O_PRESET_FULL and task.scene == 'preview'
    def click(target, **kwargs):
        assert task.scene == 'gather'
        assert target == task.O_BOSS_PRESET_ENTRY
        clicks.append(target)
        return True
    task.ocr_appear_click = click
    task.appear_then_click = lambda *args, **kwargs: False
    def select(*args):
        assert task.scene in ('window', 'preview')
        selections.append(args)
        return True
    task.switch_preset_team = select
    task._leave_boss_preset = lambda: True
    task.save_image = lambda: None
    return task, clicks, selections


def test_boss_opens_right_entry_before_selecting_team(monkeypatch):
    task, clicks, selections = boss_preset_task(monkeypatch, ['gather', 'window'])
    config = GeneralBattleConfig(preset_enable=True, preset_group=7, preset_team=1)
    assert ScriptTask._switch_boss_preset(task, config) is True
    assert clicks == [task.O_BOSS_PRESET_ENTRY]
    assert selections == [(True, 7, 1)]


def test_boss_enters_left_preset_from_formation_preview(monkeypatch):
    task, clicks, selections = boss_preset_task(monkeypatch, ['gather', 'preview'])
    config = GeneralBattleConfig(preset_enable=True, preset_group=7, preset_team=1)
    assert ScriptTask._switch_boss_preset(task, config) is True
    assert clicks == [task.O_BOSS_PRESET_ENTRY]
    assert selections == [(True, 7, 1)]


def test_boss_returns_from_preview_after_selection(monkeypatch):
    task, clicks, _ = boss_preset_task(monkeypatch, ['preview', 'gather'])
    def click(target, **kwargs):
        assert task.scene == 'preview'
        assert target == task.I_UI_BACK_BLUE
        clicks.append(target)
        return True
    task.appear_then_click = click
    assert ScriptTask._leave_boss_preset(task) is True
    assert clicks == [task.I_UI_BACK_BLUE]


def test_boss_return_is_bounded_when_arrow_does_not_work(monkeypatch):
    task, clicks, _ = boss_preset_task(monkeypatch, ['preview'])
    def click(target, **kwargs):
        assert target == task.I_UI_BACK_BLUE
        clicks.append(target)
        return True
    task.appear_then_click = click
    with pytest.raises(GameStuckError, match='gathering page did not return'):
        ScriptTask._leave_boss_preset(task)
    assert clicks == [task.I_UI_BACK_BLUE] * 3


@pytest.mark.parametrize('return_after', [45, None])
def test_boss_waits_for_auto_return_without_extending_deadline_forever(monkeypatch, return_after):
    task, clicks, _ = boss_preset_task(monkeypatch, ['preview'])
    elapsed = [0]
    class Deadline:
        def __init__(self, limit):
            self.limit = limit
        def start(self):
            self.started = elapsed[0]
            return self
        def reached(self):
            return elapsed[0] - self.started >= self.limit
    monkeypatch.setattr('tasks.DemonEncounter.script_task.Timer', Deadline)
    markers = set()
    task.device = SimpleNamespace(stuck_record_add=markers.add)
    def screenshot():
        elapsed[0] += 5
        if elapsed[0] > 60:
            assert 'BATTLE_STATUS_S' in markers
        task.scene = 'battle' if return_after and elapsed[0] >= return_after else 'preview'
    task.screenshot = screenshot
    # 即使左下角“预设”识别失败，也可凭自动返回提示识别阵容展示页。
    task.ocr_appear = lambda target: target == task.O_BOSS_PRESET_AUTO_RETURN
    def click(target, **kwargs):
        markers.clear()  # 实际点击会清空设备等待标记。
        clicks.append(target)
        return True
    task.appear_then_click = click
    if return_after:
        assert ScriptTask._leave_boss_preset(task) is True
        assert elapsed[0] == return_after
    else:
        with pytest.raises(GameStuckError, match='gathering page did not return'):
            ScriptTask._leave_boss_preset(task)
        assert elapsed[0] == 95
    assert clicks == [task.I_UI_BACK_BLUE] * 3


@pytest.mark.parametrize('scene', ['battle', 'done', 'gather', 'prepare', 'reward'])
def test_boss_return_does_not_click_after_leaving_preview(monkeypatch, scene):
    task, clicks, _ = boss_preset_task(monkeypatch, [scene])
    task.appear_then_click = lambda *args, **kwargs: pytest.fail('Must not click after preview is gone')
    assert ScriptTask._leave_boss_preset(task) is True
    assert not clicks


def test_shared_preset_opens_preview_button_and_confirms_team(monkeypatch):
    monkeypatch.setattr('tasks.Component.GeneralBattle.general_battle.time.sleep', lambda _: None)
    monkeypatch.setattr('tasks.Component.GeneralBattle.general_battle.get_color', lambda *args: (0, 0, 0))
    task = SimpleNamespace(device=SimpleNamespace(image=None), frame=0, confirmed=False)
    for name in ['I_PRESET_ENSURE', 'I_PRESENT_LESS_THAN_5', 'I_PRESET',
                 'I_PRESET_WIT_NUMBER', 'O_PRESET', 'O_PRESET_FULL']:
        setattr(task, name, name)
    task.C_PRESET_GROUP_1 = SimpleNamespace(roi_back=(0, 0, 5, 5))
    task.C_PRESET_GROUP_7 = task.C_PRESET_GROUP_1
    task.C_PRESET_TEAM_1 = SimpleNamespace(roi_back=(0, 0, 5, 5))
    task.screenshot = lambda: setattr(task, 'frame', task.frame + 1)
    task.is_in_real_battle = lambda _: False
    task.appear = lambda target: target == task.I_PRESET_ENSURE and task.frame >= 2 and not task.confirmed
    task.ocr_appear = lambda target: target == task.O_PRESET_FULL and task.frame == 1
    clicks = []
    def click(target, **kwargs):
        clicks.append(target)
        if target == task.I_PRESET_ENSURE:
            task.confirmed = True
        return True
    task.click = click
    task.appear_then_click = lambda target, **kwargs: task.appear(target) and click(target)
    task.wait_until_appear = lambda *args, **kwargs: None
    assert GeneralBattle.switch_preset_team(task, True, 7, 1) is True
    assert clicks[0] == task.O_PRESET_FULL
    assert clicks[-1] == task.I_PRESET_ENSURE
    assert task.C_PRESET_TEAM_1 in clicks


@pytest.mark.parametrize('scenes,expected_clicks', [(['battle'], 0), (['gather', 'battle'], 1), (['done'], 0)])
def test_boss_entry_stops_on_battle_or_completion(monkeypatch, scenes, expected_clicks):
    task, clicks, selections = boss_preset_task(monkeypatch, scenes)
    assert ScriptTask._switch_boss_preset(task, GeneralBattleConfig()) is False
    assert len(clicks) == expected_clicks
    assert not selections


def test_boss_entry_has_bounded_retries(monkeypatch):
    task, clicks, selections = boss_preset_task(monkeypatch, ['gather'])
    with pytest.raises(GameStuckError, match='preset window could not be opened'):
        ScriptTask._switch_boss_preset(task, GeneralBattleConfig())
    assert len(clicks) == 3
    assert not selections
