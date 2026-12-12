# Offline test of the shared Windows and container matte. Uses synthetic pixels only.
$ErrorActionPreference = 'Stop'
Add-Type -Path (Join-Path $PSScriptRoot '../converter/AvatarEdges.cs')
$matte = [AvatarEdges].GetMethod('Matte', [Reflection.BindingFlags]'Static,NonPublic')
function Invoke-TestMatte([byte[]]$Frame) {
    $arguments = [object[]]::new(1)
    $arguments[0] = $Frame
    $matte.Invoke($null, $arguments)
}

$frame = [byte[]]::new(480 * 480 * 3)
foreach ($value in 0,255) {
    [Array]::Fill[byte]($frame, $value)
    try {
        Invoke-TestMatte $frame
        throw "Uniform frame $value was accepted"
    } catch {
        if ($_.Exception.GetBaseException() -isnot [IO.InvalidDataException]) { throw }
    }
}

# The sleeve meets the left and bottom edges, covering the lower-left corner.
# A centred pose and a close-up spanning both lower corners must also work.
foreach ($width in 240,350,480) {
    [Array]::Fill[byte]($frame, 255)
    $x = if ($width -eq 240) { 120 } else { 0 }
    $bottom = if ($width -eq 240) { 400 } else { 480 }
    for ($y = 320; $y -lt $bottom; $y++) {
        [Array]::Fill[byte]($frame, 180, ($y * 480 + $x) * 3, $width * 3)
    }
    $count = Invoke-TestMatte $frame
    if ($count -lt 100000 -or $frame[0] -ne 0 -or $frame[(350 * 480 + 200) * 3] -ne 180) {
        throw "Unexpected background or lost foreground at width $width"
    }
}
Write-Output 'PASS matte checks for centred, one-corner, two-corner and uniform frames'
