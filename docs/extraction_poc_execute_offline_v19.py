"""Offline gen/dev pipeline: invoice admission must precede separate pattern proposal."""

import argparse
import copy
import json

from extraction_poc_execute_guarded_v11 import GroundedExperiment, grounded_sources, sources, reject
from extraction_poc_scaled_v19 import expand, expand_pattern, VERSION
from extraction_poc_runtime import StopRun


class OfflineExperiment(GroundedExperiment):
    def generate(self, case, arm, pattern=False):
        if not self.allow_case(case):
            raise StopRun('generation_development_only')
        if pattern and (case['split'] != 'generation' or not hasattr(self.client, 'generate_pattern')):
            raise StopRun('separate_pattern_client_and_generation_required')
        self.raw_observation = None
        purpose = self.identity['code'] + '/' + arm + '/' + case['id']
        response = copy.deepcopy(self.client.generate_candidate(case, self.data.part(case), False, arm, purpose+'/invoice'))
        wire = response.pop('value', None)
        result = reject(response['status'])
        if response['status'] == 'generated':
            try:
                raw = expand(wire)
                self.raw_observation = copy.deepcopy(raw)
                evidence = sources(self.data.path(case), self.bridge) if raw['status'] == 'extracted' else []
                result = grounded_sources(raw, evidence, self.bridge)
            except (ValueError, TypeError, KeyError, ArithmeticError) as error:
                result = reject('scaled_integer_shape_or_source_rejected', diagnostic=str(error)[:160])
        if pattern:
            response['pattern_status'] = 'not_requested_unadmitted_invoice'
            if result['status'] == 'extracted':
                proposal_response = copy.deepcopy(self.client.generate_pattern(case, self.data.part(case), arm, purpose+'/pattern'))
                value = proposal_response.pop('value', None)
                response['pattern_generation'] = proposal_response
                response['pattern_status'] = 'rejected_untrusted_pattern'
                if proposal_response['status'] == 'generated':
                    try:
                        proposal = expand_pattern(value)
                        if proposal is not None:
                            self.admit_pattern(case, proposal, result)
                            response['pattern_status'] = 'experimental_guarded_roundtrip_verified'
                    except (ValueError, TypeError, KeyError, ArithmeticError):
                        pass
        return {**result, 'generation': response, 'llm_used': True, 'wire_version': VERSION}


def main():
    parser = argparse.ArgumentParser(description='Candidato v19 somente offline; nenhum cliente externo habilitado.')
    parser.add_argument('--execute', action='store_true')
    args = parser.parse_args()
    print(json.dumps({'status': 'blocked' if args.execute else 'offline_candidate',
                      'reason': 'new_numeric_contract_requires_specific_release_and_authorization', 'external_calls': 0,
                      'credentials_loaded': False, 'external_execution_enabled': False}))
    return 1 if args.execute else 0


if __name__ == '__main__':
    raise SystemExit(main())
