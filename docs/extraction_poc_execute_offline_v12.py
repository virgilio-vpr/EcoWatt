"""Gen/dev-only v12 candidate; no reference access or external CLI execution."""

import argparse
import copy
import json

from extraction_poc_execute_guarded_v11 import GroundedExperiment, grounded_sources, sources, reject
from extraction_poc_wire_v12 import expand, VERSION
from extraction_poc_runtime import StopRun


class OfflineExperiment(GroundedExperiment):
    def generate(self, case, arm, pattern=False):
        if not self.allow_case(case):
            raise StopRun('generation_development_only')
        self.raw_observation = None
        response = copy.deepcopy(self.client.generate_candidate(case, self.data.part(case), pattern, arm,
                                                               self.identity['code'] + '/' + arm + '/' + case['id']))
        wire = response.pop('value', None)
        result = reject(response['status'])
        if response['status'] == 'generated':
            try:
                raw = expand(wire, pattern)
                self.raw_observation = copy.deepcopy(raw)
                evidence = sources(self.data.path(case), self.bridge) if raw['status'] == 'extracted' else []
                result = grounded_sources(raw, evidence, self.bridge, pattern)
                if pattern and result['status'] == 'extracted':
                    try:
                        self.admit_pattern(case, raw['pattern'], result)
                        response['pattern_status'] = 'experimental_guarded_roundtrip_verified'
                    except (ValueError, TypeError, KeyError, ArithmeticError):
                        response['pattern_status'] = 'rejected_untrusted_pattern'
            except (ValueError, TypeError, KeyError, ArithmeticError) as error:
                result = reject('wire_shape_or_source_rejected', diagnostic=str(error)[:160])
        return {**result, 'generation': response, 'llm_used': True, 'wire_version': VERSION}


def main():
    parser = argparse.ArgumentParser(description='Candidato v12 exclusivamente offline; sem credenciais ou rede.')
    parser.add_argument('--execute', action='store_true')
    args = parser.parse_args()
    print(json.dumps({'status': 'blocked' if args.execute else 'offline_candidate',
                      'reason': 'new_proposal_and_authorization_required', 'external_calls': 0,
                      'credentials_loaded': False, 'external_execution_enabled': False}))
    return 1 if args.execute else 0


if __name__ == '__main__':
    raise SystemExit(main())
