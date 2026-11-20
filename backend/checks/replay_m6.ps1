# PowerShell 7.3+, from any directory. Only the generated local database receives writes.
param([string] $Cases)
$ErrorActionPreference = 'Stop'
$PSNativeCommandUseErrorActionPreference = $true
$root = (Resolve-Path (Join-Path $PSScriptRoot '../..')).Path
$runtime = Join-Path $root '.local'
if (!$Cases) { $Cases = Join-Path $root 'eval/gold.draft.jsonl' }
$Cases = (Resolve-Path -LiteralPath $Cases).Path
$env:PATH = "$runtime\venv\Scripts;$runtime\postgres\Library\bin;$env:PATH"
$env:PGPASSFILE = Join-Path $runtime 'pgpass'
$env:TEMP = Join-Path $runtime 'tmp'
$env:TMP = $env:TEMP
$env:PYTHONUTF8 = '1'
$env:PYTHONDONTWRITEBYTECODE = '1'
$env:DATASET_MODE = 'sec'
$env:SYNTHESIS_ENABLED = '0'
$env:EMBEDDING_CACHE_DIR = ''
$pgArgs = @('-w','-h','127.0.0.1','-p','56432','-U','dealscope')
$manifest = 'sec-eaecc809801a3e234aeeae22e77fac9101c1e2872954afd9b58f96fe6b1bc361'
$clone = 'dealscope_m6_' + [guid]::NewGuid().ToString('N')
$outputDir = (New-Item -ItemType Directory -Path (Join-Path $env:TEMP $clone)).FullName
$dump = Join-Path $outputDir 'snapshot.dump'
$created = $false

function Get-ReaderState {
    $ids = foreach ($port in @(8000,5173,8001,5174)) {
        $reply = Invoke-RestMethod -NoProxy -TimeoutSec 10 -Uri "http://127.0.0.1:$port/api/v1/companies"
        $expected = if ($port -in 8000,5173) { 'fx-v1' } else { $manifest }
        if ($reply.snapshot_id -ne $expected) { throw "Unexpected snapshot on port $port" }
        "$port $expected"
    }
    # Read counts and a digest of reviewer decisions without exporting their contents.
    $sql = "SELECT (SELECT count(*) FROM diligence_query), (SELECT count(*) FROM finding), (SELECT count(*) FROM evaluation_run), (SELECT md5(coalesce(string_agg(id||review_status||coalesce(decided_at::text,''),'' ORDER BY id),'')) FROM finding)"
    return @($ids) + @(psql @pgArgs -d dealscope -X -At -v ON_ERROR_STOP=1 -c $sql)
}

Push-Location (Join-Path $root 'backend')
try {
    $env:PGOPTIONS = '-c default_transaction_read_only=on'
    $before = Get-ReaderState
    pg_dump @pgArgs -d dealscope -Fc --no-owner --no-acl --exclude-table-data=public.diligence_query --exclude-table-data=public.finding --exclude-table-data=public.finding_citation --exclude-table-data=public.evaluation_run -f $dump
    Remove-Item Env:PGOPTIONS
    createdb @pgArgs $clone
    $created = $true
    pg_restore @pgArgs -d $clone --no-acl --no-owner --exit-on-error $dump
    Remove-Item -LiteralPath $dump
    $env:DATABASE_URL = "postgresql+psycopg://dealscope@127.0.0.1:56432/$clone"
    python -m app.cli evaluate --snapshot $manifest --gold $Cases --diagnostics > (Join-Path $outputDir 'evaluation.json')
    python -m checks.verify_m6 > (Join-Path $outputDir 'retained.json')
    $env:PGOPTIONS = '-c default_transaction_read_only=on'
    $env:DATABASE_URL = 'postgresql+psycopg://dealscope@127.0.0.1:56432/dealscope'
    python checks/verify_m3.py > (Join-Path $outputDir 'finance.json')
    if (Compare-Object $before (Get-ReaderState)) { throw 'Retained reader state changed during replay' }
    Write-Output "M6 run evidence: $outputDir"
} finally {
    Remove-Item Env:PGOPTIONS -ErrorAction SilentlyContinue
    try {
        if ($created -and $clone -match '^dealscope_m6_[0-9a-f]{32}$') { dropdb @pgArgs $clone }
    } finally {
        Pop-Location
    }
}
