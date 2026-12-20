param([string]$Image,[switch]$Expand)
$ErrorActionPreference='Stop'
if(-not $Image) {
    $found=@(Get-ChildItem -LiteralPath $PSScriptRoot -File -Filter 'banana-duolite-*.img.gz')
    if($found.Count -ne 1){ throw 'Put one Duo Lite .img.gz and SHA256SUMS-duolite.txt next to this tool, or pass the image path.' }
    $Image=$found[0].FullName
}
$src=Get-Item -LiteralPath $Image
if($src.PSIsContainer -or $src.Name -notmatch '^banana-duolite-[0-9.]+-alpha\.[0-9]+\.img\.gz$') {
    throw 'This tool accepts only a Duo Lite release .img.gz.'
}
$sums=Join-Path $src.DirectoryName 'SHA256SUMS-duolite.txt'
$match=@(Get-Content -LiteralPath $sums | Where-Object { $_ -match ('^[0-9A-Fa-f]{64}\s+\*?'+[regex]::Escape($src.Name)+'$') })
if($match.Count -ne 1){ throw 'The image must have exactly one checksum entry.' }
$expected=($match[0] -split '\s+')[0]
$actual=(Get-FileHash -Algorithm SHA256 -LiteralPath $src.FullName).Hash
if($actual -ne $expected){ throw 'Checksum mismatch. Do not write this image.' }
Write-Host "PASS SHA-256: $($src.Name)" -ForegroundColor Green
if($Expand) {
    $out=Join-Path $src.DirectoryName ($src.Name -replace '\.gz$','')
    if(Test-Path -LiteralPath $out){ throw "Will not replace an existing file: $out" }
    $partial=$out+'.partial'
    if(Test-Path -LiteralPath $partial){ throw "Will not replace an existing file: $partial" }
    $outStream=$null; $inStream=$null; $unzip=$null
    try {
        $inStream=[IO.File]::OpenRead($src.FullName)
        $outStream=[IO.File]::Open($partial,[IO.FileMode]::CreateNew)
        $unzip=[IO.Compression.GZipStream]::new($inStream,[IO.Compression.CompressionMode]::Decompress)
        $unzip.CopyTo($outStream);$outStream.Flush($true)
    } finally {
        if($null -ne $unzip){$unzip.Dispose()}
        if($null -ne $inStream){$inStream.Dispose()}
        if($null -ne $outStream){$outStream.Dispose()}
    }
    [IO.File]::Move($partial,$out)
    Write-Host "Ready: $out"
}
Write-Host 'Open Raspberry Pi Imager, select Use custom and the verified image, then select only your spare microSD. The selected card will be erased.'
Write-Host 'Duo Lite only (not Plus). This tool never writes your disks or modifies Android. The handheld needs working external-SD boot support before trying the card.'
