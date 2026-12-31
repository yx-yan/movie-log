# Regenerates README.md from data/movies.json.
# Usage (from the repo root):  powershell -ExecutionPolicy Bypass -File scripts/build.ps1
$ErrorActionPreference = 'Stop'
$root = Split-Path -Parent $PSScriptRoot
$utf8 = New-Object System.Text.UTF8Encoding($false)

$json = [System.IO.File]::ReadAllText((Join-Path $root 'data/movies.json'), $utf8)
# ForEach-Object unrolls the array (Windows PowerShell 5.1 returns it as one object)
$movies = @($json | ConvertFrom-Json | ForEach-Object { $_ })

function Format-Movie($m) {
    $box = if ($m.watched) { 'x' } else { ' ' }
    $year = if ($m.year) { " ($($m.year))" } else { '' }
    $rating = if ($m.rating) { " ★ $($m.rating)" } else { '' }
    "- [$box] $($m.title)$year$rating"
}

$total = $movies.Count
$watched = @($movies | Where-Object { $_.watched }).Count
$pct = if ($total) { [math]::Round(100 * $watched / $total) } else { 0 }
$filled = [math]::Round($pct / 5)
$bar = ('█' * $filled) + ('░' * (20 - $filled))

$lines = New-Object System.Collections.Generic.List[string]
$lines.Add('# 🎬 我的观影记录')
$lines.Add('')
$lines.Add('看过的电影和想看的片单。数据在 [`data/movies.json`](data/movies.json)，网页版见 [`index.html`](index.html)（开启 GitHub Pages 后可在线浏览、搜索和筛选）。每日观影计划见 [观影日历](https://yx-yan.github.io/movie-log/calendar.html)（数据在 [`data/plan.json`](data/plan.json)）。每周一本的读书计划见 [读书日历](https://yx-yan.github.io/movie-log/books.html)（数据在 [`data/books.json`](data/books.json)）。每晚 3 分钟英语见 [用英语](https://yx-yan.github.io/movie-log/english.html)（数据在 [`data/english.json`](data/english.json)）。心情不好时翻一条 [段子](https://yx-yan.github.io/movie-log/jokes.html)（数据在 [`data/jokes.json`](data/jokes.json)）。')
$lines.Add('')
$lines.Add('## 进度')
$lines.Add('')
$lines.Add("已看 **$watched** / $total 部　``$bar`` $pct%")
$lines.Add('')
$lines.Add('| 类型 | 已看 | 总数 |')
$lines.Add('| --- | ---: | ---: |')

# Keep genres in the order they first appear in the data
$genres = New-Object System.Collections.Generic.List[string]
foreach ($m in $movies) { if (-not $genres.Contains($m.genre)) { $genres.Add($m.genre) } }

foreach ($g in $genres) {
    $inG = @($movies | Where-Object { $_.genre -eq $g })
    $w = @($inG | Where-Object { $_.watched }).Count
    $lines.Add("| $g | $w | $($inG.Count) |")
}
$lines.Add('')
$lines.Add('## 片单')

foreach ($g in $genres) {
    $lines.Add('')
    $lines.Add("### $g")
    $lines.Add('')
    # Watched first, then the rest, keeping the original order within each group
    $inG = @($movies | Where-Object { $_.genre -eq $g })
    foreach ($m in @($inG | Where-Object { $_.watched }) + @($inG | Where-Object { -not $_.watched })) {
        $lines.Add((Format-Movie $m))
    }
}

$lines.Add('')
$lines.Add('## 如何更新')
$lines.Add('')
$lines.Add('1. 编辑 `data/movies.json`：新增一条，或把看完的电影改成 `"watched": true`，再加上自己的评分，例如 `"rating": 8.5`（1 到 10 分，可以打半分）。')
$lines.Add('2. 提交并推送。GitHub Actions 会自动重新生成这个 README（本地也可以运行 `scripts/build.ps1`）。')
$lines.Add('')
$lines.Add('<!-- 本文件由 scripts/build.ps1 自动生成，请勿手动编辑 -->')

[System.IO.File]::WriteAllText((Join-Path $root 'README.md'), ($lines -join "`n") + "`n", $utf8)
Write-Host "README.md updated: $watched / $total watched"
