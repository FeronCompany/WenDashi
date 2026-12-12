"""批量数字签名校验（通过 PowerShell Get-AuthenticodeSignature）。"""
import json
import os

from .winutil import run_ps_file

_SCRIPT = r"""
$ErrorActionPreference='SilentlyContinue'
[Console]::OutputEncoding=[System.Text.Encoding]::UTF8
$paths = @(
{items}
)
$out = @()
foreach($p in $paths){
  if([string]::IsNullOrWhiteSpace($p)){ continue }
  if(-not (Test-Path -LiteralPath $p)){ continue }
  $sig = Get-AuthenticodeSignature -LiteralPath $p
  $signer = ''
  if($sig.SignerCertificate){ $signer = $sig.SignerCertificate.Subject }
  $out += [pscustomobject]@{ file=$p; status=[string]$sig.Status; issuer=$signer }
}
if($out.Count -gt 0){ $out | ConvertTo-Json -Depth 3 -Compress }
"""


def _short_signer(subject):
    for part in (subject or "").split(","):
        part = part.strip().strip('"')
        if part.startswith("CN="):
            return part[3:].strip().strip('"')
    return (subject or "").strip('"')


def check_signatures(paths, timeout=90):
    """返回 {小写路径: {"status","signer","trusted","valid"}}。"""
    uniq, seen = [], set()
    for p in paths:
        if not p:
            continue
        k = os.path.normcase(p)
        if k in seen or not os.path.isfile(p):
            continue
        seen.add(k)
        uniq.append(os.path.abspath(p))
    if not uniq:
        return {}
    items = ",\n".join("  '" + p.replace("'", "''") + "'" for p in uniq)
    raw = run_ps_file(_SCRIPT.replace("{items}", items), timeout=timeout)
    if not raw.strip():
        return {}
    try:
        data = json.loads(raw)
    except Exception:
        return {}
    if isinstance(data, dict):
        data = [data]
    out = {}
    for item in data:
        p = item.get("file") or ""
        signer = item.get("issuer") or ""
        status = item.get("status") or ""
        out[os.path.normcase(p)] = {
            "status": status,
            "signer": _short_signer(signer),
            "trusted": status == "Valid" and "O=Microsoft Corporation" in signer,
            "valid": status == "Valid",
        }
    return out
