# =============================================================================
# Radar de Expansao - pipeline ponta a ponta (wrapper de src/pipeline/run.py)
# =============================================================================
# Uso: .\run.ps1 [-modo inicial|incremental] [-fonte ibge bcb] [-sem-testes-sql]
# Sem argumentos: carga incremental (o mesmo caminho da agenda semanal do n8n).
# Requer .env preenchido (modelo em .env.example) e o banco acessivel.
# =============================================================================
[CmdletBinding()]
param(
    [Parameter(ValueFromRemainingArguments = $true)]
    [string[]]$Argumentos
)

$ErrorActionPreference = "Stop"
Set-Location $PSScriptRoot

if (-not (Test-Path ".env")) {
    Write-Error "ERRO: .env ausente. Copie .env.example para .env e preencha as credenciais."
    exit 1
}

if (-not $Argumentos -or $Argumentos.Count -eq 0) {
    $Argumentos = @("--modo", "incremental")
}

python -m src.pipeline.run @Argumentos
exit $LASTEXITCODE