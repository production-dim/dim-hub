# Publish DIM Hub: detect changed / new tools in dim_tools, build, upload to GitHub.
# Usage:
#   .\publish.ps1                                   # notes default to "Updated."
#   .\publish.ps1 -Notes "Fixed glass split on Multi/Sub materials"
#   .\publish.ps1 -DryRun                           # build + show what would upload
param(
    [string]$Notes = "",
    [switch]$DryRun
)
$ErrorActionPreference = "Stop"
$root = Split-Path -Parent $MyInvocation.MyCommand.Path

$buildArgs = @("-I", "$root\packaging\build.py")
if ($Notes) { $buildArgs += @("--notes", $Notes) }
# A dry run builds everything but leaves tools.json, published.json and version.py untouched.
if ($DryRun) { $buildArgs += "--dry-run" }
python @buildArgs
if ($LASTEXITCODE -ne 0) { throw "Build failed." }

$pubArgs = @("-I", "$root\packaging\publish.py")
if ($DryRun) { $pubArgs += "--dry-run" }
python @pubArgs
if ($LASTEXITCODE -ne 0) { throw "Publish failed." }
