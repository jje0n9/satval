param()
$ErrorActionPreference = 'Stop'
$auditEvidencePath = (Resolve-Path -LiteralPath (Join-Path $PSScriptRoot 'evidence')).Path
$auditSnapshotPath = Join-Path $auditEvidencePath 'SatVAL_rules.snapshot.P'
$auditExpectedHash = '714f74f3e69407bb0cf5a5cd594ff7c2547f5173ccafb6382dd7eed780fa8582'
if ((Get-FileHash -LiteralPath $auditSnapshotPath -Algorithm SHA256).Hash.ToLowerInvariant() -ne $auditExpectedHash) {
    throw 'The audited rules snapshot has changed.'
}
$auditImageId = 'sha256:7bc050763812b53a02d8ff4547f5a1ee9c63ca6ffa2c1549ea772ad1f3bed96d'
$auditLocalImageId = & docker image inspect --format '{{.Id}}' $auditImageId
if ($LASTEXITCODE -ne 0 -or $auditLocalImageId -ne $auditImageId) {
    throw 'The exact audited wilbercui/mulval image must already be available locally. This script does not pull images.'
}
# The host evidence directory is read-only; compilation happens only in /tmp in a disposable container.
$auditContainerScript = 'cp /audit/isolated/*.P /tmp/; for f in /audit/isolated/*.xsb; do /root/XSB/bin/xsb --quietload < "$f"; done'
$auditOutput = & docker run --rm --network none --mount "type=bind,source=$auditEvidencePath,target=/audit,readonly" $auditImageId bash -lc $auditContainerScript 2>&1
$auditExitCode = $LASTEXITCODE
$auditLogText = $auditOutput -join "`n"
$auditLogText | Set-Content -LiteralPath (Join-Path $PSScriptRoot 'reproduction-latest.log') -Encoding UTF8
if ($auditExitCode -ne 0 -or $auditLogText -match '\+\+Error|Abort|CONTROL_UNEXPECTED|\| \?- NOT_DERIVED:') {
    throw 'XSB execution failed. Inspect reproduction-latest.log.'
}
$auditCases = Get-Content -LiteralPath (Join-Path $auditEvidencePath 'counterexamples.json') -Raw -Encoding UTF8 | ConvertFrom-Json
foreach ($auditCase in $auditCases) {
    if ([regex]::Matches($auditLogText, '(?<!_)CONFIRMED:' + [regex]::Escape($auditCase.id) + '(?:\r?\n|$)').Count -ne 1) {
        throw "Expected exactly one confirmed result for $($auditCase.id)."
    }
    if ([regex]::Matches($auditLogText, 'CONTROL_NOT_DERIVED:' + [regex]::Escape($auditCase.id) + '(?:\r?\n|$)').Count -ne 1) {
        throw "Expected exactly one ablation control for $($auditCase.id)."
    }
}
Write-Output 'Verified: 14 separately executed rule counterexamples and 14 single-premise ablation controls.'
Write-Output 'These are rule-unit reproductions, not end-to-end MulVAL scenarios or validation of a proposed fix.'
