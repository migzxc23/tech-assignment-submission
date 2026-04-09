<#
.SYNOPSIS
    Pulls GitHub commits from Jan 2026 - Apr 2026 for the configured git user
    and exports them to a JSON file for analysis.
.DESCRIPTION
    Scans local git repositories, extracts commit data (messages, diffs, timestamps),
    and writes commits.json for the Python analyzer.
#>

param(
    [string]$Author = "",
    [string]$Since = "2026-01-01",
    [string]$Until = "2026-04-30",
    [string]$OutputFile = "commits.json",
    [string[]]$RepoPaths = @()
)

$ErrorActionPreference = "Stop"

# Resolve author from git config if not provided
if (-not $Author) {
    $Author = git config --global user.name 2>$null
    if (-not $Author) {
        Write-Error "No author specified and git user.name not configured."
        exit 1
    }
}

$AuthorEmail = git config --global user.email 2>$null

Write-Host "=== Git Commit Extractor ===" -ForegroundColor Cyan
Write-Host "Author : $Author ($AuthorEmail)"
Write-Host "Period : $Since to $Until"
Write-Host ""

# Auto-discover repos if none specified
if ($RepoPaths.Count -eq 0) {
    Write-Host "Auto-discovering git repositories..." -ForegroundColor Yellow
    $searchRoots = @(
        "$env:USERPROFILE\Documents\GitHub",
        "$env:USERPROFILE\Documents",
        "$env:USERPROFILE\source\repos"
    )

    $RepoPaths = @()
    foreach ($root in $searchRoots) {
        if (Test-Path $root) {
            $found = Get-ChildItem -Path $root -Directory -Recurse -Filter ".git" -Hidden -ErrorAction SilentlyContinue -Depth 4 |
                Select-Object -ExpandProperty Parent |
                Select-Object -ExpandProperty FullName
            if ($found) {
                $RepoPaths += $found
            }
        }
    }

    # Deduplicate and filter out temp/cache dirs
    $RepoPaths = $RepoPaths | Where-Object {
        $_ -notmatch '\\\.krew\\' -and
        $_ -notmatch '\\AppData\\' -and
        $_ -notmatch '\\Temp\\'
    } | Sort-Object -Unique

    if ($RepoPaths.Count -eq 0) {
        Write-Error "No git repositories found. Specify paths with -RepoPaths."
        exit 1
    }

    Write-Host "Found $($RepoPaths.Count) repo(s):" -ForegroundColor Green
    $RepoPaths | ForEach-Object { Write-Host "  - $_" }
    Write-Host ""
}

$allCommits = @()

foreach ($repoPath in $RepoPaths) {
    if (-not (Test-Path "$repoPath\.git")) {
        Write-Host "SKIP: Not a git repo: $repoPath" -ForegroundColor DarkYellow
        continue
    }

    $repoName = Split-Path $repoPath -Leaf
    Write-Host "Processing: $repoName" -ForegroundColor Cyan

    Push-Location $repoPath
    try {
        # Fetch latest to ensure we have remote commits
        git fetch --all --quiet 2>$null

        # Get all branches (local + remote)
        $branches = git branch -a --format='%(refname:short)' 2>$null |
            Where-Object { $_ -notmatch 'HEAD' } |
            Sort-Object -Unique

        $seenHashes = @{}

        foreach ($branch in $branches) {
            # Git log with detailed format: hash, author, date, subject, body
            $logFormat = "%H`t%an`t%ae`t%aI`t%s`t%b"
            $logArgs = @(
                "log", $branch,
                "--author=$Author",
                "--since=$Since",
                "--until=$Until",
                "--format=$logFormat",
                "--no-merges"
            )

            $logOutput = & git @logArgs 2>$null
            if (-not $logOutput) { continue }

            foreach ($line in $logOutput) {
                if (-not $line.Trim()) { continue }

                $parts = $line -split "`t", 6
                if ($parts.Count -lt 5) { continue }

                $hash = $parts[0]
                if ($seenHashes.ContainsKey($hash)) { continue }
                $seenHashes[$hash] = $true

                # Get diff stats for this commit
                $diffStat = git diff-tree --no-commit-id --shortstat $hash 2>$null
                $filesChanged = 0; $insertions = 0; $deletions = 0

                if ($diffStat) {
                    if ($diffStat -match '(\d+) file') { $filesChanged = [int]$Matches[1] }
                    if ($diffStat -match '(\d+) insertion') { $insertions = [int]$Matches[1] }
                    if ($diffStat -match '(\d+) deletion') { $deletions = [int]$Matches[1] }
                }

                # Get list of changed files with their extensions
                $changedFiles = git diff-tree --no-commit-id -r --name-only $hash 2>$null
                $fileList = @()
                if ($changedFiles) {
                    $fileList = @($changedFiles | Where-Object { $_.Trim() })
                }

                $commitObj = [ordered]@{
                    hash          = $hash
                    author        = $parts[1]
                    email         = $parts[2]
                    date          = $parts[3]
                    subject       = $parts[4]
                    body          = if ($parts.Count -ge 6) { $parts[5] } else { "" }
                    repo          = $repoName
                    branch        = $branch
                    files_changed = $filesChanged
                    insertions    = $insertions
                    deletions     = $deletions
                    files         = $fileList
                }

                $allCommits += $commitObj
            }
        }
    }
    finally {
        Pop-Location
    }

    $repoCount = ($allCommits | Where-Object { $_.repo -eq $repoName }).Count
    Write-Host "  Found $repoCount commit(s)" -ForegroundColor Green
}

# Sort by date
$allCommits = $allCommits | Sort-Object { [datetime]$_.date }

Write-Host ""
Write-Host "Total commits extracted: $($allCommits.Count)" -ForegroundColor Cyan

# Export to JSON
$jsonOutput = $allCommits | ConvertTo-Json -Depth 5
$jsonOutput | Out-File -FilePath $OutputFile -Encoding UTF8

Write-Host "Saved to: $OutputFile" -ForegroundColor Green
Write-Host ""
Write-Host "Next step: Run 'python analyze_commits.py' to generate the Excel report." -ForegroundColor Yellow
