param(
    [Parameter(Mandatory=$true)][string]$WorkDir,
    [Parameter(Mandatory=$true)][string]$PromptFile,
    [string]$Model = "gpt-6.3-astra",
    [string]$OutFile = ""
)
$ErrorActionPreference = "Stop"
[Console]::InputEncoding = [System.Text.Encoding]::UTF8
[Console]::OutputEncoding = [System.Text.Encoding]::UTF8

$prompt = Get-Content -Path $PromptFile -Raw -Encoding UTF8
$argsList = @(
    "exec",
    "-m", $Model,
    "-c", "mcp_servers={}",
    "--disable", "responses_websockets_v2",
    "--skip-git-repo-check",
    "--ephemeral",
    "--approve-for-me",
    "-C", $WorkDir
)
if ($OutFile) {
    $argsList += @("-o", $OutFile)
}
$argsList += "-"

$prompt | & codex @argsList
exit $LASTEXITCODE
