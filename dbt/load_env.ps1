# Usage (from the project root):  . .\dbt\load_env.ps1
# Loads .env into the current PowerShell session and points dbt to dbt\profiles.yml.
Get-Content .env | ForEach-Object {
    if ($_ -match '^\s*([A-Za-z_][A-Za-z0-9_]*)=(.*)$') {
        Set-Item -Path "Env:$($Matches[1])" -Value $Matches[2].Trim()
    }
}
$env:DBT_PROFILES_DIR = (Resolve-Path "dbt").Path
Write-Host "Environment loaded (host=$env:POSTGRES_HOST db=$env:POSTGRES_DB user=$env:POSTGRES_USER)"
$env:DBT_ENGINE_MANAGE_STATE = "false"
