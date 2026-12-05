param(
    [Parameter(Mandatory=$true)][string]$PiHost,
    [ValidateSet('launcher','runtime','artwork','controllers')][string]$Scope = 'launcher',
    [ValidateSet('none','library','session')][string]$Restart = 'none',
    [string]$IdentityFile,
    [string]$PythonExecutable = 'python',
    [switch]$Plan
)
$ErrorActionPreference = 'Stop'
$options = @('--host', $PiHost, '--scope', $Scope, '--restart', $Restart)
if ($IdentityFile) { $options += @('--identity', $IdentityFile) }
if ($Plan) { $options += '--plan' }
& $PythonExecutable "$PSScriptRoot/push_to_pi.py" @options
if ($LASTEXITCODE -ne 0) { throw "Pi update failed (exit $LASTEXITCODE)." }
