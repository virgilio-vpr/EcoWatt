import copy
import json
from pathlib import Path
import sqlite3
import tempfile
import unittest

import extraction_poc_pilot_live_v2 as live
from extraction_poc_runtime import StopRun


class PilotLiveTest(unittest.TestCase):
    def ledger(self, folder):
        path = Path(folder) / 'usage.sqlite'
        db = sqlite3.connect(path)
        db.executescript('CREATE TABLE attempts(id INTEGER PRIMARY KEY,operation TEXT UNIQUE,arm TEXT,method TEXT,created REAL,reserved_cost TEXT,result TEXT); CREATE TABLE flags(name TEXT PRIMARY KEY,value TEXT);')
        db.execute('INSERT INTO attempts VALUES(1,?,?,?,?,?,?)', ('old', 'historical', 'models.get', 0, '0.00', '{}'))
        db.commit()
        auth = {'initial_attempts': 1, 'initial_rows_sha256': live.history_digest(db, 1)}
        db.close()
        return live.PilotLedger(path, auth, 'unit-test')

    def test_stage_limits_are_persistent_and_history_is_unchanged(self):
        with tempfile.TemporaryDirectory() as directory:
            ledger = self.ledger(directory)
            try:
                for index in range(6):
                    identifier, _ = ledger.reserve(str(index), 'shared_context', 'countTokens')
                    ledger.finish(identifier, {'status': 'counted'})
                with self.assertRaises(StopRun):
                    ledger.reserve('overflow', 'shared_context', 'countTokens')
                self.assertEqual(live.history_digest(ledger.db, 1), ledger.auth['initial_rows_sha256'])
                self.assertEqual(ledger.db.execute('SELECT COUNT(*) FROM attempts').fetchone()[0], 7)
            finally:
                ledger.db.close()

    def test_interrupted_reservation_blocks_further_requests(self):
        with tempfile.TemporaryDirectory() as directory:
            ledger = self.ledger(directory)
            try:
                ledger.reserve('first', 'full', 'generateContent')
                with self.assertRaises(StopRun):
                    ledger.reserve('next', 'adaptive', 'generateContent')
                with self.assertRaises(StopRun):
                    ledger.reserve('first', 'full', 'generateContent')
            finally:
                ledger.db.close()

    def test_total_15_and_method_arm_allowlist(self):
        with tempfile.TemporaryDirectory() as directory:
            ledger = self.ledger(directory)
            try:
                for arm, method, count in [('shared_context', 'models.get', 1), ('shared_context', 'countTokens', 6),
                                           ('full', 'generateContent', 2), ('adaptive', 'generateContent', 6)]:
                    for index in range(count):
                        identifier, _ = ledger.reserve(arm + method + str(index), arm, method)
                        ledger.finish(identifier, {'status': 'ok'})
                with self.assertRaises(StopRun):
                    ledger.reserve('extra', 'adaptive', 'generateContent')
                with self.assertRaises(StopRun):
                    ledger.reserve('unknown', 'evaluation', 'generateContent')
            finally:
                ledger.db.close()

    def test_cumulative_arm_cap_prevents_network_reservation(self):
        with tempfile.TemporaryDirectory() as directory:
            ledger = self.ledger(directory)
            try:
                ledger.db.executemany('INSERT INTO attempts(operation,arm,method,created,reserved_cost,result) VALUES(?,?,?,?,?,?)',
                                      [('seed' + str(i), 'full', 'generateContent', 0, '0', '{}') for i in range(200)])
                ledger.db.commit()
                with self.assertRaises(StopRun):
                    ledger.reserve('over', 'full', 'generateContent')
            finally:
                ledger.db.close()

    def test_fallback_exactness_does_not_establish_reuse_success(self):
        rows = []
        for arm, split, count in [('full', 'generation', 2), ('adaptive', 'generation', 2), ('adaptive', 'development', 4)]:
            for index in range(count):
                rows.append({'arm': arm, 'split': split, 'scoring': {'accepted': True, 'exact_match': True, 'critical_silent_error': False},
                             'result': {'llm_used': split != 'development'}, 'financial': {'all_outputs_equal_by_item_identity': True}})
        self.assertEqual(live.summarize(rows, {'one': {}, 'two': {}}, None)['status'], 'pilot_success')
        rows[-1]['result']['llm_used'] = True
        self.assertEqual(live.summarize(rows, {'one': {}, 'two': {}}, None)['status'], 'correction_not_established')
        self.assertEqual(live.summarize([], {}, 'pilot_provider_failure_no_retry')['status'], 'pilot_inconclusive')


if __name__ == '__main__':
    unittest.main()
