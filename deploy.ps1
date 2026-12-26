$ErrorActionPreference = 'Stop'
$PSNativeCommandUseErrorActionPreference = $true
$env:Path += ";C:\Program Files\GitHub CLI"
Set-Location -LiteralPath $PSScriptRoot
$gh = 'C:\Program Files\GitHub CLI\gh.exe'
if (!(Test-Path $gh)) { $gh = (Get-Command gh).Source }
$login = & $gh api user --jq .login
if (!$login) { throw "Sign in to GitHub CLI first" }
$slug = "$login/Perception-Internships-2027"
if (git status --porcelain) { throw "Commit the reviewed project first" }
if ('origin' -notin @(git remote)) {
    & $gh repo create $slug --public --source . --remote origin --description "Summer 2027 perception and computer vision internships"
}
if ((git remote get-url origin) -ne "https://github.com/$slug.git") { throw 'Unexpected remote' }
git -c "credential.helper=" -c "credential.helper=!gh auth git-credential" push -u origin main
& $gh api --method POST "repos/$slug/pages" -f build_type=workflow
& $gh workflow run refresh.yml --repo $slug
Write-Output "https://$login.github.io/Perception-Internships-2027/"

