"""Confirmed indicator groups 69 and 82 for accomplishment categories."""
GROUPS = {
    '69': ('Outreach', (
        ('69-1', 'Health, nutrition and well-being'),
        ('69-2', 'Lifelong learning'),
        ('69-3', 'Gender equality'),
    )),
    '82': ('Volunteerism', (
        ('82-1', 'Environmental protection and conservation'),
        ('82-2', 'Community development'),
        ('82-3', 'Public health'),
    )),
}
CHOICES = tuple((code, label) for group, (_, items) in GROUPS.items()
                for code, label in items)
LABELS = dict(CHOICES)


def set_categories(activity_id, codes):
    """Replace category rows for one activity. Codes must come from GROUPS."""
    from app.models import db
    from app.models.simple_hub import HubActivityCategory
    selected = list(dict.fromkeys(code for code in (codes or []) if code in LABELS))
    existing = {row.code: row for row in
                HubActivityCategory.query.filter_by(activity_id=activity_id).all()}
    for code, row in existing.items():
        if code not in selected:
            db.session.delete(row)
    for code in selected:
        if code in existing:
            continue
        group = code.split('-', 1)[0]
        db.session.add(HubActivityCategory(
            activity_id=activity_id, group_code=group, code=code, label=LABELS[code]))
    return selected


def codes_for(activity_id):
    from app.models.simple_hub import HubActivityCategory
    return [row.code for row in HubActivityCategory.query.filter_by(
        activity_id=activity_id).order_by(HubActivityCategory.code).all()]


def category_totals(activity_ids):
    """Count activities per code without counting one activity twice."""
    from app.models.simple_hub import HubActivityCategory
    totals = {}
    for activity_id in dict.fromkeys(activity_ids or []):
        for code in codes_for(activity_id):
            totals[code] = totals.get(code, 0) + 1
    return totals
