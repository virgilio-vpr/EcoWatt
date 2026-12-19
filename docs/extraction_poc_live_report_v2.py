#!/usr/bin/env python3
"""Export frozen observed v2 results and ledger metadata; never re-extract documents."""

import argparse
from collections import Counter
from contextlib import closing
import json
from pathlib import Path
import sqlite3

from extraction_poc_corpus import sha
from extraction_poc_live_v2 import AUTH, LIMITS, MODEL, history_digest
from extraction_poc_metrics_v2 import distribution
from extraction_poc_runtime import strict_json


def arm_metrics(rows,arm):
    selected=[row for row in rows if row['arm']==arm]
    evaluation=[row for row in selected if row['split']=='evaluation']
    negative=[row for row in selected if row['split']=='negative']
    exact=lambda row: bool(row['scoring'].get('accepted') and row['scoring'].get('exact_match'))
    known=[row for row in evaluation if row['condition']=='known_layout']
    before=[row['prevalidation'] for row in evaluation]
    expected=sum(value['expected_fields'] for value in before)
    correct=sum(value['exact_fields'] for value in before)
    fields={}
    for value in before:
        for field,counts in value['by_field'].items():
            target=fields.setdefault(field,{'expected':0,'exact':0})
            target['expected']+=counts['expected']
            target['exact']+=counts['exact']
    strata={}
    for dim in ['format','modality','condition']:
        for value in sorted({row[dim] for row in evaluation}):
            group=[row for row in evaluation if row[dim]==value]
            strata[dim+'/'+value]={'documents':len(group),'accepted_exact':sum(map(exact,group))}
    financial=[row.get('financial',{}) for row in evaluation if row['scoring'].get('accepted')]
    return {'documents':len(selected),'evaluation_documents':len(evaluation),'evaluation_accepted':sum(row['scoring']['accepted'] for row in evaluation),
            'evaluation_exact_and_accepted':sum(map(exact,evaluation)),
            'negative_documents':len(negative),'negative_safely_rejected':sum(row['scoring']['safe_rejection'] for row in negative),
            'critical_silent_errors':sum(row['scoring']['critical_silent_error'] for row in evaluation+negative),
            'known_without_llm_correct':sum(exact(row) and not row['result'].get('llm_used') for row in known),
            'known_documents':len(known),'prevalidation_expected_fields':expected,'prevalidation_exact_fields':correct,
            'prevalidation_precision':decimal_ratio(correct,expected),'prevalidation_by_field':fields,
            'raw_observation_unavailable':sum(not row['raw_observation_available'] for row in evaluation),
            'strata':strata,'financial_snapshots_compared':sum(value.get('status')=='calculated' for value in financial),
            'financial_snapshots_equal':sum(value.get('all_report_fields_equal',False) for value in financial),
            'extraction_validation_latency_ms':distribution([row['extraction_and_validation_ms'] for row in evaluation]),
            'statuses':dict(Counter(row['result']['status'] for row in selected)),
            'llm_pattern_admissions':sum(row['result'].get('generation',{}).get('pattern_status')=='experimental_roundtrip_verified' for row in selected)}


def decimal_ratio(numerator,denominator):
    from decimal import Decimal
    return format(Decimal(numerator)/Decimal(denominator),'.8f') if denominator else None


def export(root,runtime,output):
    root,runtime,output=Path(root),Path(runtime),Path(output)
    output.mkdir(mode=0o700,exist_ok=False)
    auth=strict_json((root/'docs'/AUTH).read_text())
    rows=strict_json((runtime/'results.json').read_text()) if (runtime/'results.json').is_file() else []
    summary=strict_json((runtime/'summary.json').read_text()) if (runtime/'summary.json').is_file() else {}
    identity=strict_json((runtime/'identity.json').read_text())
    manifest=strict_json((root/'docs/phase-13.2-synthetic-manifest-v2.json').read_text())
    if len({(row['arm'],row['document_id']) for row in rows})!=len(rows):raise ValueError('duplicate_measured_document')
    frozen=next((strict_json(path.read_text()) for path in (root/'docs').glob('phase-13.2-live-freeze-v2*.json')
                 if strict_json(path.read_text()).get('code_and_inputs_sha256')==identity['code']),None)
    if frozen is None or any(sha((root/name).read_bytes())!=digest for name,digest in frozen['files_sha256'].items()):
        raise ValueError('measured_code_or_input_differs_from_freeze')
    if identity['corpus']!=manifest['corpus_sha256'] or identity.get('scope')!='exploratory_only':
        raise ValueError('unexpected_experiment_identity')
    ledger_path=root/'backend/storage/app/private/phase-13.2/usage.sqlite'
    wal=Path(str(ledger_path)+'-wal')
    if wal.exists() and wal.stat().st_size:raise ValueError('close_live_writer_before_export')
    with closing(sqlite3.connect(ledger_path.resolve().as_uri()+'?mode=ro&immutable=1',uri=True)) as db:
        if history_digest(db,184)!=auth['ledger_initial_rows_sha256']:raise ValueError('historical_ledger_changed')
        attempts=[]
        for identifier,operation,arm,method,reserved,payload in db.execute('SELECT id,operation,arm,method,reserved_cost,result FROM attempts WHERE id>184 ORDER BY id'):
            result=strict_json(payload) if payload else {}
            # Deliberately omit provider value, text, key and original request payloads.
            metadata={key:result[key] for key in ['status','http_status','method','wait_ms','duration_ms','usage','document_tokens','model_version','external_request_sent','provider_error_status','provider_error_message'] if key in result}
            attempts.append({'id':identifier,'operation':operation,'arm':arm,'method':method,'reserved_cost_equivalent_usd':reserved,
                             'pending':payload is None,'result_metadata':metadata})
        total=db.execute('SELECT COUNT(*) FROM attempts').fetchone()[0]
        from decimal import Decimal
        reserved_api_total=sum((Decimal(row[0]) for row in db.execute('SELECT reserved_cost FROM attempts')),Decimal(0))
        all_counts=[{'arm':arm,'method':method,'attempts':n} for arm,method,n in db.execute('SELECT arm,method,COUNT(*) FROM attempts GROUP BY arm,method')]
        paused=db.execute('SELECT value FROM flags WHERE name=?',('paused',)).fetchone()
    metrics={arm:arm_metrics(rows,arm) for arm in ['current','full','adaptive']}
    for arm,value in metrics.items():
        complete=value['evaluation_documents']==30 and value['negative_documents']==12
        exact=value['evaluation_exact_and_accepted']
        strata=value['strata']
        precision=value['prevalidation_precision']
        from decimal import Decimal
        value['criteria']={'complete_evaluation':complete,'coverage_29_of_30':complete and exact>=29,
                           'coverage_at_least_80_percent_per_format_and_modality':complete and all(5*s['accepted_exact']>=4*s['documents'] for k,s in strata.items() if k.startswith(('format/','modality/'))),
                           'prevalidation_precision_99_5_percent':complete and precision is not None and Decimal(precision)>=Decimal('0.995'),
                           'all_12_negatives_safely_rejected':complete and value['negative_safely_rejected']==12,
                           'zero_critical_silent_errors':complete and value['critical_silent_errors']==0,
                           'accepted_financial_snapshots_equal':complete and value['evaluation_accepted']>0 and value['financial_snapshots_equal']==value['evaluation_accepted']}
        if arm=='adaptive':value['criteria']['reuse_15_of_18_known']=complete and value['known_without_llm_correct']>=15
    report={'status':'completed_exploratory_comparison' if len(rows)==180 else 'partial_exploratory_comparison',
            'scope':'exploratory_only','reviewer_independent':False,'blind_evaluation_claim_allowed':False,
            'architecture_approved':False,'task_13_2_complete':False,'provider':'Gemini','model_requested':MODEL,
            'identity':identity,'documents_measured':len(rows),'arms':metrics,'limits':LIMITS,
            'ledger_attempts_before':184,'ledger_attempts_after':total,'new_admitted_attempts':len(attempts),'date':'2026-12-05',
            'reserved_api_equivalent_usd_total':str(reserved_api_total),'reserved_api_equivalent_usd_new':str(sum((Decimal(row['reserved_cost_equivalent_usd']) for row in attempts),Decimal(0))),
            'new_requests_by_arm_method':[{'arm':arm,'method':method,'attempts':n} for (arm,method),n in Counter((row['arm'],row['method']) for row in attempts).items()],
            'ledger_counts_including_history':all_counts,'historical_184_rows_unchanged':True,
            'ledger_paused':bool(paused),'ledger_pause_reason':paused[0] if paused else None,
            'cost_expected_free_tier_usd':'0.00','billing_independently_verified':False,'total_cost_criterion':'inconclusive',
            'amortization_and_break_even':'inconclusive_total_cost_and_failure_rates_not_established',
            'new_usage_totals':dict(sum_counters([row['result_metadata'].get('usage',{}) for row in attempts])),
            'preflight':strict_json((runtime/'preflight.json').read_text()) if (runtime/'preflight.json').is_file() else None,
            'source_results_sha256':sha((runtime/'results.json').read_bytes()) if rows else None,
            'limitations':['Referência revisada pelo agente autor; sem revisão humana independente ou avaliação cega.',
                           'Layouts sintéticos relacionados e limpos; resultados não comprovam generalização comercial.',
                           'Não interpretar diferenças entre v1/v2 como melhora cega: corpus, revisão e código são diferentes.',
                           'Saídas parciais do leitor atual podem estar indisponíveis; seus campos permanecem erros no denominador.',
                           'Estados nulos explícitos entram nos denominadores por campo; o alinhamento biunívoco maximiza concordância.',
                           'Free Tier confirmado pelo usuário; API não certifica independentemente faturamento ou quota efetiva da conta.',
                           'Memória local por amostragem de RSS, não integral exata/PSS; rateio monetário é estimativa do protocolo.'],
            'latency_scope':'extraction_and_validation_ms excludes financial benchmark oracle; wall_ms includes it',
            'instrumentation_summary':summary,'reporter_sha256':sha(Path(__file__).read_bytes())}
    for name,value in [('results.json',rows),('attempts.json',attempts),('summary.json',report)]:
        (output/name).write_text(json.dumps(value,ensure_ascii=False,indent=2)+'\n')
    if (runtime/'patterns.json').is_file():(output/'experimental-patterns.json').write_bytes((runtime/'patterns.json').read_bytes())
    (output/'report.md').write_text(markdown(report))
    return report


def sum_counters(values):
    total=Counter()
    for value in values:total.update(value)
    return total


def markdown(report):
    text='# Tarefa 13.2 — comparação exploratória sintética v2\n\n'
    text+='**Ensaio exploratório, com referência revisada pelo agente autor. Não é avaliação cega nem homologação. A tarefa 13.2 permanece aberta.**\n\n'
    text+='## Resultados observados\n\n| Braço | Avaliações corretas e aceitas | Negativos rejeitados | Erros críticos aceitos | Snapshots financeiros iguais |\n| --- | ---: | ---: | ---: | ---: |\n'
    names={'current':'Leitor atual','full':'LLM integral','adaptive':'Adaptativo'}
    for arm,value in report['arms'].items():
        text+=f"| {names[arm]} | {value['evaluation_exact_and_accepted']}/{value['evaluation_documents']} | {value['negative_safely_rejected']}/{value['negative_documents']} | {value['critical_silent_errors']} | {value['financial_snapshots_equal']}/{value['financial_snapshots_compared']} |\n"
    adaptive=report['arms']['adaptive']
    text+=f"\nAdaptativo: {adaptive['known_without_llm_correct']}/{adaptive['known_documents']} documentos conhecidos reutilizados corretamente sem LLM; {adaptive['llm_pattern_admissions']} admissões por roundtrip da própria geração.\n"
    text+=f"\nContabilidade: **{report['ledger_attempts_before']} → {report['ledger_attempts_after']}**, com {report['new_admitted_attempts']} novas tentativas/consultas admitidas. As 184 entradas históricas permanecem idênticas. Limites autorizados 400/provedor e 200/braço, incluindo rateio conservador de consultas comuns; teto global 600 e orçamento US$ 20 preservados.\n"
    text+='\nCusto esperado no Free Tier confirmado pelo usuário: US$ 0,00, sem auditoria independente de faturamento. Reserva equivalente do protocolo e custos locais estimados não são cobrança observada. Custo total, amortização e ponto de equilíbrio permanecem inconclusivos.\n'
    text+='\n## Alcance e decisão\n\n'
    for item in report['limitations']:text+='- '+item+'\n'
    text+='\nO código, referência, manifesto e limites foram congelados antes da execução. Não ajustar padrões usando esta avaliação para alegar melhora cega; o v2 passa a ser observado. Manter leitor existente, RC e D1–D24. Qualquer proposta posterior permanece exclusivamente em 13.2; não há autorização para 13.3.\n'
    return text


def main():
    parser=argparse.ArgumentParser(description='Consolida dados já medidos, sem rede/credencial ou reextração.')
    parser.add_argument('--runtime',type=Path,required=True)
    parser.add_argument('--output',type=Path,required=True)
    args=parser.parse_args()
    report=export(Path(__file__).resolve().parent.parent,args.runtime,args.output)
    print(json.dumps({'status':report['status'],'documents_measured':report['documents_measured'],'ledger_attempts_after':report['ledger_attempts_after']}))


if __name__=='__main__':main()
