"""Tests for the studiomuse.gui GTK helper classes (run without gi)."""

from pathlib import Path

import pytest

from gui.background_task_runner import BackgroundTaskRunner
from gui.css_loader import CssLoader
from gui.dropdown_filler import DropdownFiller
from gui.message_presenter import MessagePresenter  # noqa: F401  (imports gi-free)
from gui.ui_loader import UILoader
from gui.widget_registry import MissingWidgetError, WidgetRegistry


class FakeCombo:
    """Minimal Gtk.ComboBoxText stand-in recording list-model state."""

    def __init__(self) -> None:
        self.items: list[str] = []
        self.active: int = -1

    def remove_all(self) -> None:
        self.items = []

    def append_text(self, text: str) -> None:
        self.items.append(text)

    def set_active(self, index: int) -> None:
        self.active = index

    def get_active_text(self) -> str | None:
        if 0 <= self.active < len(self.items):
            return self.items[self.active]
        return None

    def get_model(self) -> list[tuple[str, ...]]:
        return [(item,) for item in self.items]


class FakeBuilder:
    """Minimal Gtk.Builder stand-in serving objects from a dict."""

    def __init__(self, objects: dict[str, object]) -> None:
        self._objects = objects

    def get_object(self, name: str) -> object:
        return self._objects.get(name)


class TestResolveSelection:
    @pytest.mark.parametrize(
        "active_text, expected",
        [
            (None, None),
            ("-- Select a physical palette --", None),
            ("Oils", "Oils"),
        ],
    )
    def test_placeholder_and_nothing_read_as_no_selection(self, active_text, expected):
        filler = DropdownFiller("-- Select a physical palette --")
        assert (
            filler.resolve_selection(active_text, "-- Select a physical palette --")
            == expected
        )


class TestDropdownFiller:
    PLACEHOLDER = "-- Select --"

    def make_filler(self) -> DropdownFiller:
        return DropdownFiller(self.PLACEHOLDER)

    def test_fill_prepends_placeholder_selects_it_and_lists_names(self):
        combo = FakeCombo()
        self.make_filler().fill(combo, ("Oils", "Acrylics"))
        assert combo.items == [self.PLACEHOLDER, "Oils", "Acrylics"]
        assert combo.active == 0

    def test_selected_name_is_none_while_placeholder_is_active(self):
        combo = FakeCombo()
        filler = self.make_filler()
        filler.fill(combo, ("Oils", "Acrylics"))
        assert filler.selected_name(combo) is None

    def test_selected_name_returns_the_real_selection(self):
        combo = FakeCombo()
        filler = self.make_filler()
        filler.fill(combo, ("Oils", "Acrylics"))
        filler.select(combo, "Acrylics")
        assert filler.selected_name(combo) == "Acrylics"

    def test_selected_name_is_none_when_nothing_is_active(self):
        combo = FakeCombo()
        filler = self.make_filler()
        filler.fill(combo, ("Oils",))
        combo.set_active(-1)
        assert filler.selected_name(combo) is None

    def test_select_activates_the_matching_row_and_returns_true(self):
        combo = FakeCombo()
        filler = self.make_filler()
        filler.fill(combo, ("Oils", "Acrylics"))
        assert filler.select(combo, "Acrylics") is True
        assert combo.active == 2

    def test_select_missing_name_returns_false_and_keeps_selection(self):
        combo = FakeCombo()
        filler = self.make_filler()
        filler.fill(combo, ("Oils",))
        assert filler.select(combo, "Gouache") is False
        assert combo.active == 0


class TestBackgroundTaskRunner:
    @staticmethod
    def make_inline_runner() -> BackgroundTaskRunner:
        """Run work and deliver callbacks immediately, like the spec fakes."""
        return BackgroundTaskRunner(
            schedule=lambda callback: callback(), start=lambda worker: worker()
        )

    def test_result_reaches_on_done(self):
        delivered: list = []
        runner = self.make_inline_runner()

        runner.run(lambda: 7, delivered.append, delivered.append)

        assert delivered == [7]

    def test_error_reaches_on_error_and_on_done_is_not_called(self):
        delivered: list = []
        runner = self.make_inline_runner()

        def work() -> int:
            raise ValueError("bad input")

        runner.run(
            work,
            lambda result: delivered.append(("done", result)),
            lambda error: delivered.append(("error", error)),
        )

        assert len(delivered) == 1
        kind, error = delivered[0]
        assert kind == "error"
        assert isinstance(error, ValueError)
        assert str(error) == "bad input"

    def test_error_reaches_on_error_when_delivery_runs_later(self):
        """GLib runs the callback after the worker's except block has ended."""
        scheduled: list = []
        delivered: list = []
        runner = BackgroundTaskRunner(
            schedule=scheduled.append, start=lambda worker: worker()
        )

        def work() -> int:
            raise ValueError("backend failed")

        runner.run(work, delivered.append, delivered.append)
        scheduled[0]()

        assert len(delivered) == 1
        assert str(delivered[0]) == "backend failed"

    def test_scheduled_callable_returns_false_so_glib_runs_it_once(self):
        scheduled: list = []
        runner = BackgroundTaskRunner(
            schedule=scheduled.append, start=lambda worker: worker()
        )

        runner.run(lambda: 1, lambda result: None, lambda error: None)

        assert len(scheduled) == 1
        assert scheduled[0]() is False


class TestWidgetRegistry:
    def test_collect_returns_every_present_widget(self):
        builder = FakeBuilder({"submitButton": "button", "resultTextView": "view"})

        widgets = WidgetRegistry().collect(builder, ("submitButton", "resultTextView"))

        assert widgets == {"submitButton": "button", "resultTextView": "view"}

    def test_collect_names_every_missing_id(self):
        builder = FakeBuilder({"submitButton": "button"})

        with pytest.raises(MissingWidgetError) as raised:
            WidgetRegistry().collect(builder, ("submitButton", "colorSwatch", "entryText"))

        message = str(raised.value)
        assert "colorSwatch" in message
        assert "entryText" in message


class TestUILoader:
    def test_load_notebook_missing_category_raises_naming_the_path(self, tmp_path):
        loader = UILoader(tmp_path)

        with pytest.raises(FileNotFoundError) as raised:
            loader.load_notebook("analysis")

        expected = tmp_path / "analysis" / "analysis_notebook.xml"
        assert str(expected) in str(raised.value)

    def test_load_main_window_missing_raises_naming_the_path(self, tmp_path):
        loader = UILoader(tmp_path)

        with pytest.raises(FileNotFoundError) as raised:
            loader.load_main_window()

        assert str(tmp_path / "main_window.xml") in str(raised.value)


class TestCssLoader:
    def test_missing_file_raises_before_any_gi_use(self, tmp_path):
        loader = CssLoader()

        with pytest.raises(FileNotFoundError) as raised:
            loader.load(tmp_path / "theme.css")

        assert str(tmp_path / "theme.css") in str(raised.value)
