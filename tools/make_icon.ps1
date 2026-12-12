#requires -version 5.1
<#
  文大师图标生成器：绘制多尺寸 PNG（渐变圆角方块 + 白色“文”字）。
  用法：powershell -ExecutionPolicy Bypass -File tools\make_icon.ps1
  生成物：assets\png\app_<size>.png，随后由 tools\build_icon.py 合成 assets\app.ico
#>
Add-Type -AssemblyName System.Drawing

$root = Split-Path -Parent $PSScriptRoot
$pngDir = Join-Path $root 'assets\png'
New-Item -ItemType Directory -Force -Path $pngDir | Out-Null

function New-AppIcon([int]$size) {
    $bmp = New-Object System.Drawing.Bitmap($size, $size, [System.Drawing.Imaging.PixelFormat]::Format32bppArgb)
    $g = [System.Drawing.Graphics]::FromImage($bmp)
    $g.SmoothingMode = [System.Drawing.Drawing2D.SmoothingMode]::AntiAlias
    $g.InterpolationMode = [System.Drawing.Drawing2D.InterpolationMode]::HighQualityBicubic
    $g.PixelOffsetMode = [System.Drawing.Drawing2D.PixelOffsetMode]::HighQuality
    $g.TextRenderingHint = [System.Drawing.Text.TextRenderingHint]::AntiAliasGridFit
    $g.Clear([System.Drawing.Color]::Transparent)

    $pad = [math]::Max(0.5, $size * 0.04)
    $rect = New-Object System.Drawing.RectangleF($pad, $pad, ($size - 2 * $pad), ($size - 2 * $pad))
    $radius = $size * 0.22
    $d = $radius * 2

    # 圆角方块路径
    $path = New-Object System.Drawing.Drawing2D.GraphicsPath
    $path.AddArc($rect.X, $rect.Y, $d, $d, 180, 90)
    $path.AddArc(($rect.Right - $d), $rect.Y, $d, $d, 270, 90)
    $path.AddArc(($rect.Right - $d), ($rect.Bottom - $d), $d, $d, 0, 90)
    $path.AddArc($rect.X, ($rect.Bottom - $d), $d, $d, 90, 90)
    $path.CloseFigure()

    # 品牌蓝渐变（左上 → 右下）
    $bg = New-Object System.Drawing.Drawing2D.LinearGradientBrush(
        (New-Object System.Drawing.PointF($rect.X, $rect.Y)),
        (New-Object System.Drawing.PointF($rect.Right, $rect.Bottom)),
        [System.Drawing.Color]::FromArgb(255, 0x5A, 0x9B, 0xFF),
        [System.Drawing.Color]::FromArgb(255, 0x1A, 0x4C, 0xC8))
    $g.FillPath($bg, $path)

    # 顶部柔光：与底板同路径的竖直渐变，无接缝（小尺寸省略避免发灰）
    $gb = $null
    if ($size -ge 48) {
        $gb = New-Object System.Drawing.Drawing2D.LinearGradientBrush(
            (New-Object System.Drawing.PointF($rect.X, $rect.Y)),
            (New-Object System.Drawing.PointF($rect.X, $rect.Bottom)),
            [System.Drawing.Color]::FromArgb(46, 255, 255, 255),
            [System.Drawing.Color]::FromArgb(0, 255, 255, 255))
        $g.FillPath($gb, $path)
    }

    # 底部柔和暗边
    $edge = New-Object System.Drawing.Pen([System.Drawing.Color]::FromArgb(38, 0, 0, 0), [math]::Max(1.0, $size * 0.012))
    $g.DrawPath($edge, $path)

    # 居中文字“文”（小尺寸略放大以保持辨识度）
    $ratio = if ($size -ge 48) { 0.54 } elseif ($size -ge 32) { 0.60 } else { 0.64 }
    $fontSize = [float]($size * $ratio)
    $font = New-Object System.Drawing.Font('Microsoft YaHei UI', $fontSize,
        [System.Drawing.FontStyle]::Bold, [System.Drawing.GraphicsUnit]::Pixel)
    $fmt = New-Object System.Drawing.StringFormat
    $fmt.Alignment = [System.Drawing.StringAlignment]::Center
    $fmt.LineAlignment = [System.Drawing.StringAlignment]::Center
    $fmt.FormatFlags = [System.Drawing.StringFormatFlags]::NoClip

    $lift = $size * 0.015
    $shadowRect = New-Object System.Drawing.RectangleF(0, ($lift + [math]::Max(0.8, $size * 0.012)), $size, $size)
    $textRect = New-Object System.Drawing.RectangleF(0, $lift, $size, $size)
    $shadow = New-Object System.Drawing.SolidBrush([System.Drawing.Color]::FromArgb(48, 0, 0, 0))
    $white = New-Object System.Drawing.SolidBrush([System.Drawing.Color]::White)
    if ($size -ge 32) { $g.DrawString('文', $font, $shadow, $shadowRect, $fmt) }
    $g.DrawString('文', $font, $white, $textRect, $fmt)

    $shadow.Dispose(); $white.Dispose(); $font.Dispose(); $edge.Dispose()
    if ($gb) { $gb.Dispose() }
    $bg.Dispose(); $path.Dispose(); $g.Dispose()

    $file = Join-Path $pngDir ("app_{0}.png" -f $size)
    $bmp.Save($file, [System.Drawing.Imaging.ImageFormat]::Png)
    $bmp.Dispose()
    Write-Host ("  generated {0}" -f $file) -ForegroundColor Cyan
}

foreach ($s in 256, 128, 64, 48, 44, 32, 24, 16) { New-AppIcon $s }
Write-Host "  图标 PNG 生成完成" -ForegroundColor Green
