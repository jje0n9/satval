"""Loopback editor API. Physical preview uses the existing generator, not Prolog."""
from __future__ import annotations

import io
from contextlib import asynccontextmanager
import json
from pathlib import Path
import re
import tempfile
from urllib.parse import urlparse
from uuid import uuid4
import zipfile

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse, JSONResponse, Response
from fastapi.staticfiles import StaticFiles
from starlette.middleware.trustedhost import TrustedHostMiddleware
import yaml

from satval_project import Project, import_project, load_project
from satval_project.scenario import UniqueKeyLoader, json_values
from satval_project.exchange import export_static, conversion_report
from .editor import CAPABILITIES, FACT_FORMS, edit, new_project
from .public_sources import GROUPS as PUBLIC_SOURCE_GROUPS
from satval_project.inventory import MATERIALS
from . import dfd, physical, analysis
from .v2 import router as v2_router
from .onboard import FUNCTIONS as ONBOARD_FUNCTIONS

ROOT = Path(__file__).resolve().parents[1]


def view(project: Project) -> dict:
    # Ensure all data returned to the browser is JSON-safe, including imported YAML.
    dfd.prepare(project)
    json.dumps(project.to_dict(), allow_nan=False)
    return {"project": project.to_dict(), "graph": dfd.project_graph(project),
            "issues": [issue.to_dict() for issue in project.validate()],
            "static_text": project.static_text(),
            "static_export_text": export_static(project),
            "conversion": conversion_report(project), "physical_key": physical.fingerprint(project),
            "analysis_key": analysis.fingerprint(project),
            "scenario_text": yaml.safe_dump(project.scenario, allow_unicode=True, sort_keys=False)}


def import_files(files: list[dict], name: str | None = None) -> Project:
    """Resolve includes ONLY against uploaded texts, never against host paths."""
    texts = {}
    for item in files:
        filename = str(item["name"]).replace("\\", "/").split("/")[-1]
        if filename in texts:
            raise ValueError(f"Multiple files have the same name: {filename}")
        texts[filename] = item["text"]
    statics = [key for key in texts if key.lower().endswith(".p")]
    scenarios = [key for key in texts if key.lower() in {"scenario.yaml", "scenario.yml"}]
    if len(statics) != 1 or (len(texts) > 1 and len(scenarios) != 1):
        raise ValueError("Select one static.P. To include a scenario, also select scenario.yaml and its referenced YAML files.")
    data = json_values(yaml.load(texts[scenarios[0]], Loader=UniqueKeyLoader)) if scenarios else {}
    if not isinstance(data, dict):
        raise ValueError("scenario.yaml must contain one YAML object.")
    with tempfile.TemporaryDirectory(prefix="satval-import-") as directory:
        base = Path(directory)
        includes = data.get("include")
        if includes:
            if not isinstance(includes, dict):
                raise ValueError("include must be a YAML object.")
            def uploaded(reference):
                if not isinstance(reference, str):
                    raise ValueError("Enter a file name in include.")
                key = reference.replace("\\", "/").split("/")[-1]
                if key not in texts or not key.lower().endswith((".yaml", ".yml")):
                    raise ValueError(f"Also select the include file: {reference}")
                safe_name = uuid4().hex + ".yaml"
                (base / safe_name).write_text(texts[key], encoding="utf-8")
                return safe_name
            resolved = {"attacker": uploaded(includes.get("attacker"))}
            if includes.get("ground_station"):
                resolved["ground_station"] = uploaded(includes["ground_station"])
            satellites = includes.get("satellites", [])
            if isinstance(satellites, str):
                satellites = [satellites]
            if not isinstance(satellites, list):
                raise ValueError("include.satellites must contain a list of files.")
            resolved["satellites"] = [uploaded(s) for s in satellites]
            data["include"] = resolved
        scenario_path = base / "scenario.yaml" if scenarios else None
        if scenario_path is not None:
            scenario_path.write_text(yaml.safe_dump(data), encoding="utf-8")
        (base / "static.P").write_text(texts[statics[0]], encoding="utf-8")
        project = import_project(base / "static.P", scenario_path, name=name)
        if name is None and project.name == base.name:
            project.name = "Imported model"
        project.provenance["uploaded_files"] = list(texts)
        return project


def create_app(storage: Path | None = None, analysis_directory: Path | None = None) -> FastAPI:
    storage = Path(storage) if storage is not None else ROOT / "workspace_data" / "projects"
    jobs = analysis.JobManager(analysis_directory or storage.parent / 'analyses')
    @asynccontextmanager
    async def lifespan(app):
        jobs.recover()
        yield
        if jobs.active: jobs.cancel(jobs.active)
    app = FastAPI(title="SatVAL DFD Editor", docs_url=None, redoc_url=None, lifespan=lifespan)
    app.include_router(v2_router)
    app.state.analysis_jobs = jobs
    app.add_middleware(TrustedHostMiddleware, allowed_hosts=["127.0.0.1", "localhost", "testserver"])

    @app.middleware("http")
    async def local_requests(request: Request, call_next):
        origin = request.headers.get("origin")
        if origin and urlparse(origin).hostname not in {"127.0.0.1", "localhost", "testserver"}:
            return JSONResponse({"detail": "This request is allowed only from the local editor."}, status_code=403)
        if int(request.headers.get("content-length", "0")) > 10 * 1024 * 1024:
            return JSONResponse({"detail": "Projects must be 10 MB or smaller."}, status_code=413)
        return await call_next(request)

    @app.exception_handler(ValueError)
    @app.exception_handler(TypeError)
    @app.exception_handler(KeyError)
    @app.exception_handler(yaml.YAMLError)
    async def bad_input(request, exc):
        return JSONResponse({"detail": str(exc)}, status_code=422)

    def saved_path(identifier: str) -> Path:
        if not re.fullmatch(r"[0-9a-f]{32}", identifier):
            raise HTTPException(400, "Invalid save ID.")
        return storage / f"{identifier}.satval.json"

    def list_saved():
        result = []
        for path in storage.glob("*.satval.json"):
            try:
                project = load_project(path)
                result.append({"id": path.name.split(".")[0], "name": project.name,
                               "modified": path.stat().st_mtime})
            except (ValueError, OSError):
                continue
        return sorted(result, key=lambda row: row["modified"], reverse=True)

    @app.get("/api/health")
    def health():
        return {"status": "ok", "version": "0.2.0"}

    @app.get('/api/analyses')
    def analyses():
        return jobs.history()

    @app.post('/api/analyses')
    def start_analysis(body: dict):
        try:
            status = jobs.start(Project.from_dict(body['project']), body.get('options'))
            return JSONResponse(status, status_code=202)
        except analysis.AnalysisInputError as exc:
            return JSONResponse({'detail':str(exc), 'issues':exc.issues}, status_code=422)
        except analysis.AnalysisBusy as exc:
            return JSONResponse({'detail':str(exc)}, status_code=409)

    def analysis_lookup(job_id):
        try: return jobs.status(job_id)
        except KeyError as exc: raise HTTPException(404, 'Analysis record not found.') from exc

    @app.get('/api/analyses/{job_id}')
    def analysis_status(job_id: str):
        return analysis_lookup(job_id)

    @app.post('/api/analyses/{job_id}/cancel')
    def analysis_cancel(job_id: str):
        analysis_lookup(job_id)
        return jobs.cancel(job_id)

    @app.get('/api/analyses/{job_id}/result')
    def analysis_result(job_id: str):
        analysis_lookup(job_id)
        return jobs.result(job_id)

    @app.get('/api/analyses/{job_id}/paths/{path_id}')
    def analysis_path(job_id: str, path_id: str):
        analysis_lookup(job_id)
        try: return jobs.path(job_id, path_id)
        except KeyError as exc: raise HTTPException(404, 'Attack path not found.') from exc

    @app.get('/api/analyses/{job_id}/log')
    def analysis_log(job_id: str):
        analysis_lookup(job_id)
        path = jobs.folder(job_id)/'run.log'
        if not path.exists(): return {'text':''}
        with path.open('rb') as stream:
            stream.seek(max(0, path.stat().st_size-24000))
            return {'text':stream.read().decode('utf-8', errors='replace')}

    @app.get('/api/analyses/{job_id}/download')
    def analysis_download(job_id: str):
        analysis_lookup(job_id)
        return FileResponse(jobs.download(job_id), media_type='application/zip', filename=f'satval-analysis-{job_id[:8]}.zip')

    @app.get("/api/bootstrap")
    def bootstrap():
        from satval_project.goals import GOAL_TEMPLATES
        return {"capabilities": {k: v for k, v in CAPABILITIES.items() if k != "hasValidCredential"},
                "fact_forms": FACT_FORMS, "goal_templates": GOAL_TEMPLATES, "public_source_groups": PUBLIC_SOURCE_GROUPS,
                "onboard_functions": ONBOARD_FUNCTIONS,
                "storage_materials": MATERIALS, "component_templates": dfd.palette(), "saved": list_saved()}

    @app.get("/api/examples/{name}")
    def example(name: str):
        if name == "storage_inventory":
            project = import_project(ROOT / "tests/fixtures/legacy/storage_inventory/static.P", name="Ground-station storage and local accounts")
            for asset, label in {"gs_main": "Mission ground station", "ops_archive": "Operations record store",
                                 "sat_a": "Satellite A", "sat_b": "Satellite B"}.items():
                project.diagram["nodes"][asset]["label"] = label
            return view(project)
        if name == "space_dfd":
            from .templates import space_example
            return view(space_example())
        if name not in {"e01", "e02"}:
            raise HTTPException(404, "Example not found.")
        project = load_project(ROOT / "tests" / "fixtures" / "legacy" / "projects" / f"{name}.satval.json")
        project.name = "RF replay attack model" if name == "e01" else "Cross-satellite component model"
        from .templates import analysis_example_layout
        analysis_example_layout(project, name)
        return view(project)

    @app.post("/api/project/new")
    def new(body: dict):
        return view(new_project(body.get("name", "New system model")))

    @app.post("/api/project/view")
    def project_view(body: dict):
        return view(Project.from_dict(body["project"]))

    @app.post("/api/project/edit")
    def project_edit(body: dict):
        return view(edit(Project.from_dict(body["project"]), body["operation"]))

    @app.post("/api/project/physical")
    def physical_preview(body: dict):
        return physical.calculate(Project.from_dict(body["project"]))

    @app.post("/api/project/import")
    def project_import(body: dict):
        return view(import_files(body["files"], body.get("name")))

    @app.get("/api/saved")
    def saved():
        return list_saved()

    @app.post("/api/saved")
    def save(body: dict):
        identifier = body.get("id") or uuid4().hex
        project = Project.from_dict(body["project"])
        view(project)
        project.save(saved_path(identifier))
        return {"id": identifier, "name": project.name}

    @app.get("/api/saved/{identifier}")
    def restore(identifier: str):
        path = saved_path(identifier)
        if not path.exists():
            raise HTTPException(404, "Saved project not found.")
        return view(load_project(path))

    @app.post("/api/project/export")
    def export(body: dict):
        project = Project.from_dict(body["project"])
        issues = project.validate()
        if any(i.severity == "error" for i in issues):
            return JSONResponse({"detail": "Resolve input validation errors before exporting.",
                                 "issues": [i.to_dict() for i in issues]}, status_code=422)
        conversion = conversion_report(project)
        buffer = io.BytesIO()
        with zipfile.ZipFile(buffer, "w", zipfile.ZIP_DEFLATED) as archive:
            archive.writestr("static.P", export_static(project))
            archive.writestr("scenario.yaml", yaml.safe_dump(project.scenario, allow_unicode=True, sort_keys=False))
            archive.writestr("project.satval.json", json.dumps(project.to_dict(), ensure_ascii=False, indent=2))
            archive.writestr("conversion-report.json", json.dumps(conversion, ensure_ascii=False, indent=2))
        return Response(buffer.getvalue(), media_type="application/zip",
                        headers={"Content-Disposition": 'attachment; filename="satval-inputs.zip"'})

    dist = ROOT / "web" / "dist"
    if (dist / "assets").exists():
        app.mount("/assets", StaticFiles(directory=dist / "assets"), name="assets")

    @app.get("/")
    def index():
        if not (dist / "index.html").exists():
            raise HTTPException(503, "Run pnpm build in the web directory first.")
        return FileResponse(dist / "index.html")

    @app.get("/legacy.html")
    def legacy_editor():
        if not (dist / "legacy.html").exists():
            raise HTTPException(503, "Run pnpm build in the web directory.")
        return FileResponse(dist / "legacy.html")

    @app.get("/favicon.svg", include_in_schema=False)
    def favicon():
        return FileResponse(ROOT / "web" / "public" / "favicon.svg", media_type="image/svg+xml")

    return app


app = create_app()
