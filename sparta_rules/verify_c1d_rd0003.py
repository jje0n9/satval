"""Compare the C1-D baseline with an evidence-labelled AcidRain resource variant."""
from __future__ import annotations

import json
import subprocess
from pathlib import Path

from satval_rules.verify import xsb_program
from sparta_rules.static_generator import generate_static

ROOT = Path(__file__).resolve().parents[1]
BASE = ROOT / "examples/projects/c1-d.satval-v2.json"
VARIANT = ROOT / "examples/projects/c1-d-acidrain-assumption.satval-v2.json"
OUT = ROOT / "outputs/01a230a3-292e-7120-9d10-c47b92441870/c1d_rd0003_verification"


def compile_static(path: Path) -> str:
    js = """
import {readFileSync} from 'node:fs';
import {compileModel} from './web/src/v2/model.js';
const project = JSON.parse(readFileSync(process.argv[1], 'utf8'));
console.log(JSON.stringify(compileModel(project.model)));
"""
    compiled = json.loads(subprocess.check_output(
        ["node", "--input-type=module", "-e", js, str(path)],
        cwd=ROOT, text=True, encoding="utf-8"))
    return generate_static(compiled["system"], compiled["settings"]).prolog(
        compiled["settings"]["goal"])


def main() -> int:
    variant = json.loads(BASE.read_text(encoding="utf-8"))
    case = variant["model"]["caseStudy"]
    case["id"] = "C1-D AcidRain resource assumption"
    case["revision"] = int(case.get("revision", 0)) + 1
    case["actorNotes"].append({
        "title": "검증 가정 · AcidRain 실행 파일을 공격 자원으로 보유",
        "detail": "Slowik (2024) 16쪽은 공격자가 AcidRain을 개발하고 관리 인프라에 준비했다고 기록한다. 이 변형에서는 실행 전에 해당 파일을 보유한 상태를 공격자 초기 자원으로 둔다. 획득 경로와 시각은 특정하지 않는다. 기존 C1-D 원본의 초기 자원 목록은 변경하지 않았다.",
        "pages": [16],
    })
    variant["model"]["resources"].append({
        "id": "acidrain_payload",
        "name": "AcidRain 와이퍼 실행 파일",
        "mode": "held",
        "type": "exploit_tool",
        "evidence": {
            "title": "공격자 보유 자원 · AcidRain",
            "detail": "Slowik (2024) 16쪽 RD-0003 행은 AcidRain 개발을, RD-0004.02 행은 관리 인프라에서의 준비를 기술한다. SPARTA RD-0003.01은 payload에 바이너리도 포함한다. 이 자원은 준비 이전에 보유했다는 시나리오 가정이며, 조달 방법은 주장하지 않는다.",
            "pages": [16],
        },
    })
    VARIANT.write_text(json.dumps(variant, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    OUT.mkdir(parents=True, exist_ok=True)
    base_static = compile_static(BASE)
    variant_static = compile_static(VARIANT)
    (OUT / "baseline.static.P").write_text(base_static, encoding="utf-8")
    (OUT / "acidrain.static.P").write_text(variant_static, encoding="utf-8")
    def facts(prolog: str) -> list[str]:
        return [line[:-1] for line in prolog.splitlines()
                if line and not line.startswith(("%", "attackGoal("))]

    common = ["groundFoothold(modem_management,customer_modem)",
              "groundLateralReach(turin_vpn,modem_management)"]
    later = ["payloadStaged(_,_)", "stagedOperation(_)",
             "malwareInstalled(customer_modem)",
             "maliciousCodeEffect(customer_modem,wiper)",
             "impact(customer_modem,'IMP-0010')"]
    cases = [
        {"id": "baseline", "facts": facts(base_static), "yes": common,
         "no": ["attackerControls(_,exploit_tool)", "cyberCapability(_,exploit_tool)"] + later},
        {"id": "acidrain_assumption", "facts": facts(variant_static),
         "yes": common + ["attackerControls(acidrain_payload,exploit_tool)",
                          "cyberCapability(acidrain_payload,exploit_tool)"],
         "no": later},
        {"id": "hypothetical_write_scope",
         "facts": facts(variant_static) + ["credentialScope(vpn_login,modem_management,write)"],
         "yes": common + ["cyberCapability(acidrain_payload,exploit_tool)"],
         "no": later},
    ]
    rules = (ROOT / "satval_rules_v2.P").read_text(encoding="utf-8")
    for case in cases:
        (OUT / (case["id"] + ".P")).write_text(xsb_program(rules, case), encoding="utf-8")
        (OUT / (case["id"] + ".xsb")).write_text(
            f"['/tmp/{case['id']}.P'],run.\n", encoding="ascii")
    (OUT / "cases.txt").write_text("\n".join(c["id"] for c in cases) + "\n", encoding="ascii", newline="\n")
    shell = ('cp /audit/*.P /tmp/; while read name; '
             'do /root/XSB/bin/xsb --quietload < "/audit/$name.xsb"; '
             'done < /audit/cases.txt')
    result = subprocess.run(
        ["docker", "run", "--rm", "--network", "none", "--mount",
         f"type=bind,source={OUT.resolve()},target=/audit,readonly",
         "wilbercui/mulval", "bash", "-lc", shell],
        capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=90)
    log = result.stdout + "\n" + result.stderr
    (OUT / "xsb.log").write_text(log, encoding="utf-8")
    expected = sum(len(case["yes"]) + len(case["no"]) for case in cases)
    failures = [line for line in log.splitlines() if "FAIL:" in line or "++Error" in line or "Abort" in line]
    report = {
        "cases": [{"id": c["id"], "yes": c["yes"], "no": c["no"]} for c in cases],
        "expected_assertions": expected,
        "passed_assertions": log.count("PASS:"),
        "failures": failures,
        "returncode": result.returncode,
    }
    report["passed"] = result.returncode == 0 and report["passed_assertions"] == expected and not failures
    (OUT / "report.json").write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(report, ensure_ascii=False, indent=2))
    return 0 if report["passed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
