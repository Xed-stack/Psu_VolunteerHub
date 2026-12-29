"""Opt-in checks for the six measured workflows on isolated data."""
import pytest
from playwright.sync_api import expect

from tests.qa_batch_80 import app, server, run_journeys


class JourneyAudit:
    def __init__(self, mode):
        self.mode = mode
        self.issues = []
        width, height = {'phone': (390, 844), 'zoom': (683, 384),
                         'keyboard': (1366, 768), 'text': (1366, 768)}[mode]
        self.options = dict(viewport=dict(width=width, height=height),
                            device_scale_factor=2 if mode in ('phone', 'zoom') else 1,
                            is_mobile=mode == 'phone', has_touch=mode == 'phone')

    def prepare(self, context):
        if self.mode == 'text':
            context.add_init_script("""document.addEventListener('DOMContentLoaded', () => {
                document.documentElement.style.setProperty('font-size', '200%', 'important')
            })""")

    def layout(self, page, label):
        if self.mode == 'text':
            assert page.evaluate('getComputedStyle(document.documentElement).fontSize') == '32px'
        overflow = page.evaluate('document.documentElement.scrollWidth - innerWidth')
        if overflow > 1:
            self.issues.append(f'{label}: page overflows by {overflow}px')

    def field(self, page, target, label):
        expect(target).to_be_visible()
        self.layout(page, label)
        if self.mode == 'keyboard':
            for count in range(151):
                if target.evaluate('el => el === document.activeElement'):
                    break
                page.keyboard.press('Tab')
            else:
                pytest.fail(f'Cannot tab to {label} on {page.url}')
            print(label, count, 'Tabs')
            expect(target).to_be_in_viewport()
            assert target.evaluate('el => el.matches(":focus-visible")'), label
        if self.mode == 'phone':
            size = target.evaluate("""el => {
                const control = el.labels?.[0] && el.type === 'checkbox' ? el.labels[0] : el
                const rect = control.getBoundingClientRect()
                return [rect.width, rect.height]
            }""")
            if min(size) < 44:
                self.issues.append(f'{label}: target {size} below 44px')

    def activate(self, page, target, label):
        target = target.locator('xpath=ancestor-or-self::*[self::a or self::button or self::input or self::summary][1]')
        self.field(page, target, label)
        if self.mode == 'keyboard':
            target.press('Space' if target.evaluate("el => el.type === 'checkbox'") else 'Enter')
        elif self.mode == 'phone':
            target.tap()
        else:
            target.click()


@pytest.mark.parametrize('mode,via_listing', [
    ('phone', False), ('phone', True), ('keyboard', False), ('zoom', True), ('text', False),
])
def test_accessible_journeys(app, server, monkeypatch, mode, via_listing):
    audit = JourneyAudit(mode)
    cover_format = {'phone': 'JPEG', 'zoom': 'WEBP'}.get(mode, 'PNG')
    run_journeys(app, server, via_listing, monkeypatch, audit, cover_format)
    assert not audit.issues, audit.issues
