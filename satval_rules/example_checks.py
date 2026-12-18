"""Generate physical evidence for real examples before checking rule ablations."""
from pathlib import Path
import subprocess
import sys
from satval_project.prolog import parse_document


def example_scenarios(root: Path, output: Path) -> list[dict]:
    cases=[]
    for short,name in [('e01','e01_rf_replay_from_scratch'),('e02','e02_component_cross_sat_linked')]:
        for revision in ('baseline','reviewed'):
            source=root/'examples'/name
            static=(root/'docs/rule-update-2026-11-05/example-baseline'/f'{short}.static.P'
                    if revision=='baseline' else source/'static.P')
            directory=output/'physical_examples'/short/revision
            directory.mkdir(parents=True,exist_ok=True)
            command=[sys.executable,'-X','utf8','-m','satval_input_generator',
                     '--scenario',str(source/'scenario.yaml'),'--static',str(static),
                     '--rules',str(root/'SatVAL_rules.P'),'--out',str(directory/'input.P')]
            result=subprocess.run(command,cwd=root,capture_output=True,text=True,encoding='utf-8',timeout=120)
            (directory/'run.log').write_text(result.stdout+result.stderr,encoding='utf-8')
            if result.returncode:raise RuntimeError(f'Physical preprocessing failed: {directory}')
            statements=parse_document((directory/'input.P').read_text(encoding='utf-8'))
            if any(s.opaque for s in statements):raise ValueError('Unsupported physical example input')
            goals=[s.fact.arguments[0] for s in statements if s.fact and s.fact.predicate=='attackGoal']
            facts=[s.fact.render().rstrip('.') for s in statements if s.fact and s.fact.predicate!='attackGoal']
            cases.append(dict(id=f'physical_{short}_{revision}',facts=facts,
                              yes=goals if revision=='reviewed' else [],no=goals if revision=='baseline' else [],
                              kind='physical_example'))
            if revision=='baseline':continue
            if short=='e01':
                removals={
                    'command_artifact':lambda f:f.startswith('commandEchoOnDownlink('),
                    'replay_context':lambda f:f.startswith('replayContextAllowed('),
                    'temporal_order':lambda f:f.startswith('linkPrecedes('),
                    'uplink_frame':lambda f:f.startswith('linkCapable(red_team, sat_main, uplink, frame)'),
                }
            else:
                removals={
                    'router_weakness':lambda f:f.startswith('vulExists(relay_isl_router,'),
                    'target_weakness':lambda f:f.startswith('vulExists(target_payload_gateway,'),
                    'temporal_order':lambda f:f.startswith('temporalCrosslinkStep('),
                    'isl_frame':lambda f:f.startswith('linkCapable(sat_relay, sat_target, isl, frame)'),
                }
            for label,remove in removals.items():
                reduced=[f for f in facts if not remove(f)]
                if len(reduced)==len(facts):raise ValueError(f'Ablation did not remove evidence: {short}/{label}')
                cases.append(dict(id=f'physical_{short}_without_{label}',facts=reduced,yes=[],no=goals,kind='physical_ablation'))
    return cases
