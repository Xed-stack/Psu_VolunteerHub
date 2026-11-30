"""Add five submitted campus commitments to the synthetic demo's Goal Test AOP goal.

Operates only on a .qa-report-year-temp SQLite demo database. No operational data.
"""
import argparse
import json
import sqlite3
import uuid
from datetime import datetime
from pathlib import Path

DB = Path('.qa-report-year-temp/report_demo_new.sqlite')
GOAL_TITLE = 'Goal Test'
COUNT = 2


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--database', default=str(DB))
    args = ap.parse_args()
    path = Path(args.database)
    if '.qa-report-year-temp' not in path.parts or path.suffix != '.sqlite':
        raise SystemExit('Only .sqlite files inside .qa-report-year-temp are allowed.')

    con = sqlite3.connect(path)
    goal = con.execute(
        """SELECT t.id, t.indicator_id FROM annual_targets t
           JOIN annual_indicators i ON i.id = t.indicator_id
           JOIN annual_plans p ON p.id = i.plan_id
           WHERE t.workflow_kind='director_goal' AND i.name=? AND p.year=2026
           ORDER BY t.id DESC LIMIT 1""", (GOAL_TITLE,)).fetchone()
    if not goal:
        raise SystemExit('Goal Test (2026) not found in the demo database.')
    goal_id, indicator_id = goal

    campuses = [r[0] for r in con.execute(
        """SELECT c.id FROM campuses c
           JOIN annual_targets t ON t.campus_id = c.id AND t.workflow_kind='campus_commitment'
           GROUP BY c.id ORDER BY c.id LIMIT 5""")]
    if len(campuses) < 5:
        campuses = [r[0] for r in con.execute('SELECT id FROM campuses ORDER BY id LIMIT 5')]
    proposer = con.execute('SELECT id FROM users ORDER BY id LIMIT 1').fetchone()[0]

    existing = {r[0] for r in con.execute(
        'SELECT campus_id FROM annual_targets WHERE director_target_id=? AND workflow_kind=?',
        (goal_id, 'campus_commitment'))}
    added = []
    now = datetime.utcnow().isoformat(sep=' ')
    for campus_id in campuses:
        if campus_id in existing:
            continue
        key = f'synthetic-goal-commitment:{uuid.uuid4().hex}'
        cur = con.execute(
            """INSERT INTO annual_targets
               (source_key, indicator_id, campus_id, target_value, comparison_rule,
                is_active, workflow_kind, director_target_id, version)
               VALUES (?,?,?,?,?,?,?,?,?)""",
            (key, indicator_id, campus_id, COUNT, 'gte', 1, 'campus_commitment', goal_id, 1))
        target_id = cur.lastrowid
        con.execute(
            """INSERT INTO annual_goal_proposals
               (campus_id, published_target_id, payload, status, proposed_by_id, created_at,
                submitted_at, history, workflow_kind, director_target_id, version)
               VALUES (?,?,?,?,?,?,?,?,?,?,?)""",
            (campus_id, target_id,
             json.dumps({'target_value': COUNT, 'note': 'Synthetic demo commitment'}),
             'submitted', proposer, now, now,
             json.dumps([{'action': 'commitment_submitted', 'at': now}]),
             'campus_commitment', goal_id, 1))
        added.append(campus_id)

    con.commit()
    con.close()
    print({'goal_id': goal_id, 'added_campuses': added, 'count_each': COUNT})


if __name__ == '__main__':
    main()
