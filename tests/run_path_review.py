"""Re-run the user's snapshot and bundled examples after proof enumeration changes."""
from pathlib import Path
import json
import time
from satval_project import load_project
from satval_web.analysis import JobManager, ACTIVE
from tests.verify_web_paths import audit

ROOT=Path(__file__).resolve().parents[1]


def main():
    old=ROOT/'workspace_data/analyses/5a2baa4b74b144218f704ba7df11e057'
    output=ROOT/'workspace_data/path_review'
    jobs=JobManager(output/'runs')
    summaries=[]
    for name,project_file in [('user_snapshot',old/'project.json'),
        ('e01',ROOT/'tests/fixtures/legacy/projects/e01.satval.json'),('e02',ROOT/'tests/fixtures/legacy/projects/e02.satval.json')]:
        project=load_project(project_file)
        job=jobs.start(project)
        deadline=time.monotonic()+180
        while jobs.status(job['id'])['state'] in ACTIVE or jobs.active:
            assert time.monotonic()<deadline
            time.sleep(.1)
        assert jobs.status(job['id'])['state']=='completed', jobs.status(job['id'])
        result=jobs.result(job['id'])
        assert result['goals'][0]['reachable']
        report=audit(jobs.folder(job['id']),output/name)
        assert report['passed'],report
        if name=='user_snapshot':
            assert (old/'static.P').read_text()==(jobs.folder(job['id'])/'static.P').read_text()
            assert (old/'scenario.yaml').read_text()==(jobs.folder(job['id'])/'scenario.yaml').read_text()
            assert (old/'rules.P').read_text()==(jobs.folder(job['id'])/'rules.P').read_text()
            before=json.loads((old/'goal_1/paths.json').read_text())['paths']
            after=json.loads((jobs.folder(job['id'])/'goal_1/paths.json').read_text())['paths']
            assert {p['path_id'] for p in after}=={p['path_id'] for p in before[:6]}
            assert all((p['risk'],p['P_path'])==next((b['risk'],b['P_path']) for b in before if b['path_id']==p['path_id']) for p in after)
        evidence=jobs.path(job['id'],result['paths'][0]['id'])
        assert evidence['link_evidence']
        summaries.append(dict(name=name,job_id=job['id'],threats=len(result['threats']),paths=len(result['paths']),
            audit=report,first_path_link_evidence=len(evidence['link_evidence'])))
    (ROOT/'docs/path-review-2026-11-06.json').write_text(json.dumps(summaries,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')


if __name__=='__main__': main()
