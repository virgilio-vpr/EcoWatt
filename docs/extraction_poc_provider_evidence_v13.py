"""Offline future transport candidate: preserve safe HTTP evidence, never retry."""

import argparse
import json
import re
import sqlite3

from extraction_poc_pilot_v12 import PilotClient
from extraction_poc_runtime import StopRun, strict_json

VERSION = '13.2-provider-error-evidence-v13'


def safe_evidence(value, key):
    if not isinstance(value, dict):
        return {}
    evidence = {}
    status = value.get('provider_error_status')
    if isinstance(status, str) and re.fullmatch(r'[A-Z][A-Z0-9_]{0,79}', status) and (not key or key not in status):
        evidence['provider_error_status'] = status
    message = value.get('provider_error_message')
    if isinstance(message, str) and message:
        if key:
            message = message.replace(key, '[redacted]')
        evidence['provider_error_message'] = ' '.join(message.split())[:2000]
    return evidence


class DiagnosticClient(PilotClient):
    def _persist_error_evidence(self, operation, arm, method):
        evidence = safe_evidence(getattr(self, 'safe_error', None), self.key)
        if not evidence:
            return
        # The historical helper looked up an unprefixed operation. Restrict this
        # addition to the current client's namespace, arm/method and new rows.
        identifier = self.ledger.namespace + operation
        row = self.ledger.db.execute(
            'SELECT id,result FROM attempts WHERE operation=? AND arm=? AND method=? AND id>?',
            (identifier, arm, method, self.ledger.initial)).fetchone()
        if row is None or row[1] is None:
            return
        result = strict_json(row[1])
        if not isinstance(result, dict) or result.get('status') != 'http_error':
            return
        result.update(evidence)
        self.ledger.db.execute('UPDATE attempts SET result=? WHERE id=? AND id>?',
                               (json.dumps(result), row[0], self.ledger.initial))
        self.ledger.db.commit()

    def call(self, operation, arm, method, payload):
        try:
            return super().call(operation, arm, method, payload)
        except StopRun:
            try:
                self._persist_error_evidence(operation, arm, method)
            except (sqlite3.Error, ValueError, TypeError, KeyError):
                # Failure to add optional evidence must not replace the original
                # stopping exception, erase the reservation or trigger a retry.
                pass
            raise


def main():
    parser = argparse.ArgumentParser(description='Diagnostico futuro offline; nenhuma execucao externa habilitada.')
    parser.add_argument('--execute', action='store_true')
    args = parser.parse_args()
    print(json.dumps({'version': VERSION, 'status': 'blocked' if args.execute else 'offline_candidate',
                      'external_calls': 0, 'credentials_loaded': False,
                      'external_execution_enabled': False, 'retry_enabled': False}))
    return 1 if args.execute else 0


if __name__ == '__main__':
    raise SystemExit(main())
